"""Interactors to import workouts kept in a spreadsheet."""

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
from typing import Any
from uuid import UUID
from uuid import uuid4
from zoneinfo import ZoneInfo

from personal_core.application.interactor import Command

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IImportRepository
from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.interfaces.sheet_reader import ISheetReader
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.entities.journal import ImportBatch
from gymlog.domain.entities.journal import Measurement
from gymlog.domain.entities.session import SNAPSHOT_SCHEMA
from gymlog.domain.entities.session import SessionItem
from gymlog.domain.entities.session import SetEntry
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SessionSource
from gymlog.domain.enums.training import SessionStatus
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus
from gymlog.domain.exceptions.training import ResultInvalidError
from gymlog.domain.importing import ISSUE_INHERITED
from gymlog.domain.importing import ISSUE_UNKNOWN_EXERCISE
from gymlog.domain.importing import ISSUE_UNPARSED
from gymlog.domain.importing import parse_book
from gymlog.domain.results import SetResult

IMPORTED_NAME = "Імпортоване тренування"
STATUS_PREVIEW = "preview"
STATUS_APPLIED = "applied"
STATUS_REVERTED = "reverted"


@dataclass
class StageImportInput:
    """An uploaded file."""

    ctx: MutationContext
    filename: str
    content: bytes


class StageImportCommand(Command[StageImportInput, dict[str, Any]]):
    """Dry run: recognise the file and show it, without touching history."""

    def __init__(
        self,
        guard: MutationGuard,
        reader: ISheetReader,
        imports: IImportRepository,
        exercises: IExerciseRepository,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._reader = reader
        self._imports = imports
        self._exercises = exercises

    async def execute(self, input_data: StageImportInput) -> dict[str, Any]:
        """Parse, stage and return the preview."""

        async def action() -> dict[str, Any]:
            owner_id = input_data.ctx.owner_id
            book = parse_book(
                self._reader.read(input_data.filename, input_data.content)
            )
            known = await self._imports.known_fingerprints(owner_id)
            matcher = ExerciseMatcher(await self._exercises.list_all(owner_id))
            payload = book.to_dict()
            for row in payload["rows"]:
                row["already_imported"] = row["fingerprint"] in known
            names = dict.fromkeys(r["exercise_name"] for r in payload["rows"])
            payload["exercises"] = [
                {"name": name, "variant_id": matcher.match(name)} for name in names
            ]
            batch = ImportBatch(
                id=uuid4(),
                owner_id=owner_id,
                filename=input_data.filename,
                file_hash=hashlib.sha256(input_data.content).hexdigest(),
                payload=payload,
            )
            await self._imports.add(batch)
            return import_view(batch)

        return await self._guard.run(input_data.ctx, action)


@dataclass
class ApplyImportInput:
    """The owner's decisions about everything doubtful."""

    ctx: MutationContext
    batch_id: UUID
    year: int | None
    mapping: dict[str, UUID | None]
    accept_inherited: bool = False
    excluded: frozenset[str] = frozenset()


class ApplyImportCommand(Command[ApplyImportInput, dict[str, Any]]):
    """Turn a staged file into finished workouts and measurements."""

    def __init__(
        self,
        guard: MutationGuard,
        clock: IClock,
        owners: IOwnerRepository,
        imports: IImportRepository,
        exercises: IExerciseRepository,
        sessions: ISessionRepository,
        measurements: IMeasurementRepository,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._clock = clock
        self._owners = owners
        self._imports = imports
        self._exercises = exercises
        self._sessions = sessions
        self._measurements = measurements

    async def execute(self, input_data: ApplyImportInput) -> dict[str, Any]:
        """Apply once; rows already in the history are left alone."""
        return await self._guard.run(input_data.ctx, lambda: self._apply(input_data))

    async def _apply(self, data: ApplyImportInput) -> dict[str, Any]:
        owner_id = data.ctx.owner_id
        batch = await self._imports.get(owner_id, data.batch_id)
        owner = await self._owners.get(owner_id)
        if batch is None or owner is None:
            raise NotFoundError
        if batch.status != STATUS_PREVIEW:
            raise ConflictError(message="Цей файл уже опрацьовано")
        zone = ZoneInfo(owner.timezone)
        today = self._clock.now().astimezone(zone).date()
        exercises = {e.id: e for e in await self._exercises.list_all(owner_id)}
        known = await self._imports.known_fingerprints(owner_id)
        groups: dict[tuple[date, str], list[SessionItem]] = defaultdict(list)
        left_out: list[dict[str, str]] = []
        for row in batch.payload["rows"]:
            when = _resolve_date(row, data.year)
            exercise = exercises.get(data.mapping.get(row["exercise_name"]))
            item = None
            reason = _refusal(row, data, known)
            if reason is None and exercise is None:
                reason = ISSUE_UNKNOWN_EXERCISE
            elif reason is None and when > today:
                reason = "future_date"
            elif reason is None and exercise is not None:
                item = _build_item(row, exercise, len(groups[when, row["session_key"]]))
                reason = None if item else "mode_mismatch"
            if item is not None:
                groups[when, row["session_key"]].append(item)
            if reason is not None:
                left_out.append(
                    {
                        "cell": f"{row['sheet']}!{row['cell']}",
                        "raw": row["raw"],
                        "reason": reason,
                    }
                )
        created = 0
        described = {s["key"]: s for s in batch.payload["sessions"]}
        for (when, key), items in sorted(groups.items()):
            if not items:
                continue
            about = described.get(key, {})
            noon = datetime.combine(when, time(12), zone).astimezone(UTC)
            await self._sessions.add(
                TrainingSession(
                    id=uuid4(),
                    owner_id=owner_id,
                    started_at=noon,
                    ended_at=noon + timedelta(seconds=about.get("duration_s") or 0),
                    local_date=when,
                    timezone=owner.timezone,
                    name=about.get("name") or IMPORTED_NAME,
                    note=about.get("note"),
                    plan_snapshot={"schema": SNAPSHOT_SCHEMA, "items": []},
                    status=SessionStatus.FINISHED,
                    source=SessionSource.IMPORT,
                    import_batch_id=batch.id,
                    items=items,
                )
            )
            created += 1
        saved = await self._import_measurements(batch, data.year, today, owner_id)
        batch.status = STATUS_APPLIED
        batch.payload = {
            **batch.payload,
            "result": {
                "sessions": created,
                "measurements": saved,
                "left_out": left_out,
            },
        }
        return import_view(batch)

    async def _import_measurements(
        self, batch: ImportBatch, year: int | None, today: date, owner_id: UUID
    ) -> int:
        stored = {
            (m.local_date, m.metric_key)
            for m in await self._measurements.list_between(owner_id, None, None)
        }
        saved = 0
        for row in batch.payload["measurements"]:
            when = _resolve_date(row, year)
            slot = (when, row["metric_key"])
            if when > today or slot in stored:
                continue
            stored.add(slot)
            saved += 1
            await self._measurements.add(
                Measurement(
                    owner_id=owner_id,
                    local_date=when,
                    metric_key=row["metric_key"],
                    value_int=row["value_int"],
                    unit=row["unit"],
                )
            )
        return saved


@dataclass
class RevertImportInput:
    """A batch to undo."""

    ctx: MutationContext
    batch_id: UUID


class RevertImportCommand(Command[RevertImportInput, dict[str, Any]]):
    """Remove the workouts an import created."""

    def __init__(self, guard: MutationGuard, imports: IImportRepository) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._imports = imports

    async def execute(self, input_data: RevertImportInput) -> dict[str, Any]:
        """Undo the import; workouts entered in the app are never affected."""

        async def action() -> dict[str, Any]:
            owner_id = input_data.ctx.owner_id
            batch = await self._imports.get(owner_id, input_data.batch_id)
            if batch is None:
                raise NotFoundError
            if batch.status != STATUS_APPLIED:
                raise ConflictError(message="Цей імпорт не застосовано")
            await self._imports.delete_sessions(owner_id, input_data.batch_id)
            batch.status = STATUS_REVERTED
            return import_view(batch)

        return await self._guard.run(input_data.ctx, action)


def import_view(batch: ImportBatch) -> dict[str, Any]:
    """JSON-safe batch."""
    return {
        "id": str(batch.id),
        "filename": batch.filename,
        "status": batch.status,
        **batch.payload,
        "result": batch.payload.get("result"),
    }


class ExerciseMatcher:
    """Finds a catalog exercise by an exact name or synonym."""

    def __init__(self, exercises: list[Exercise]) -> None:
        """Index names and synonyms; an ambiguous one matches nothing."""
        self._index: dict[str, set[str]] = defaultdict(set)
        for exercise in exercises:
            if exercise.archived:
                continue
            for name in (exercise.name, *exercise.aliases):
                self._index[_normal(name)].add(str(exercise.id))

    def match(self, name: str) -> str | None:
        """Return the only exact match, if there is one."""
        found = self._index.get(_normal(name), set())
        return next(iter(found)) if len(found) == 1 else None


def _normal(name: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", name.casefold()).split())


def _refusal(
    row: dict[str, Any], data: ApplyImportInput, known: set[str]
) -> str | None:
    """Why a recognised row must not become history."""
    if row["fingerprint"] in data.excluded:
        return "excluded"
    if row["fingerprint"] in known:
        return "already_imported"
    if ISSUE_UNPARSED in row["issues"] or not row["sets"]:
        return ISSUE_UNPARSED
    if ISSUE_INHERITED in row["issues"] and not data.accept_inherited:
        return ISSUE_INHERITED
    return None


def _resolve_date(row: dict[str, Any], year: int | None) -> date:
    resolved = row["year"] or year
    if resolved is None:
        raise RequestInvalidError(message="Вкажіть рік для дат без року")
    try:
        return date(resolved, row["month"], row["day"])
    except ValueError as exc:
        raise RequestInvalidError(
            message=f"Дати {row['date_raw']} немає у {resolved} році"
        ) from exc


def _build_item(
    row: dict[str, Any], exercise: Exercise, position: int
) -> SessionItem | None:
    """Assemble a card or refuse when the numbers do not fit the exercise."""
    if exercise.id is None:
        return None
    sets = []
    for index, parsed in enumerate(row["sets"]):
        result = SetResult(
            load_g=parsed["load_g"],
            load_unknown=exercise.mode.is_loaded and parsed["load_g"] is None,
            reps=parsed["reps"],
            seconds=parsed["seconds"],
            rir=parsed["rir"],
        )
        kind = SetKind.WARMUP if parsed["warmup"] else SetKind.WORK
        if exercise.mode is LoadMode.CARDIO:
            kind = SetKind.CARDIO
        try:
            result.validate(exercise.mode)
        except ResultInvalidError:
            return None
        sets.append(
            SetEntry(
                id=uuid4(),
                position=index,
                kind=kind,
                status=SetStatus.DONE,
                actual=result.to_dict(),
            )
        )
    return SessionItem(
        id=uuid4(),
        variant_id=exercise.id,
        exercise=exercise.snapshot(),
        position=position,
        note=row["note"],
        import_fingerprint=row["fingerprint"],
        sets=sets,
    )
