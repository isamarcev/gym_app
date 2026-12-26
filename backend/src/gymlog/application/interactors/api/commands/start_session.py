"""Interactor to start a workout."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID
from uuid import uuid4
from zoneinfo import ZoneInfo

from personal_core.application.interactor import Command

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.services.previous_results import PreviousResults
from gymlog.application.views.program import planned_set_view
from gymlog.application.views.session import session_view
from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.session import SNAPSHOT_SCHEMA
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.entities.session import build_item
from gymlog.domain.entities.session import new_set_ids
from gymlog.domain.enums.training import SlotStatus
from gymlog.domain.template import TemplateDay

FREE_SESSION_NAME = "Вільне тренування"


@dataclass
class StartSessionInput:
    """A slot of the round, a repeat of a program day, or nothing (free)."""

    ctx: MutationContext
    slot_id: UUID | None = None
    program_id: UUID | None = None
    day_key: str | None = None


@dataclass
class _DaySource:
    program: Program
    revision: ProgramRevision
    day: TemplateDay


class StartSessionCommand(Command[StartSessionInput, dict[str, Any]]):
    """Copy the plan of the day into a new session."""

    def __init__(
        self,
        guard: MutationGuard,
        clock: IClock,
        owners: IOwnerRepository,
        programs: IProgramRepository,
        slots: ISlotRepository,
        sessions: ISessionRepository,
        exercises: IExerciseRepository,
        previous: PreviousResults,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._clock = clock
        self._owners = owners
        self._programs = programs
        self._slots = slots
        self._sessions = sessions
        self._exercises = exercises
        self._previous = previous

    async def execute(self, input_data: StartSessionInput) -> dict[str, Any]:
        """Start unless another workout is open."""
        return await self._guard.run(input_data.ctx, lambda: self._apply(input_data))

    async def _apply(self, data: StartSessionInput) -> dict[str, Any]:
        owner_id = data.ctx.owner_id
        active = await self._sessions.get_active(owner_id)
        if active is not None:
            raise ConflictError(
                code="session.active",
                message="У вас уже є відкрите тренування",
                details={"session_id": str(active.id)},
            )
        owner = await self._owners.get(owner_id)
        if owner is None:
            raise NotFoundError
        source = await self._source(data)
        now = self._clock.now()
        session = TrainingSession(
            id=uuid4(),
            owner_id=owner_id,
            started_at=now,
            local_date=now.astimezone(ZoneInfo(owner.timezone)).date(),
            timezone=owner.timezone,
            name=source.day.name if source else FREE_SESSION_NAME,
            plan_snapshot={"schema": SNAPSHOT_SCHEMA, "items": []},
            slot_id=data.slot_id,
            program_id=source.program.id if source else None,
            revision_id=source.revision.id if source else None,
            day_key=source.day.key if source else None,
        )
        if source is not None:
            await self._copy_plan(session, source)
        await self._sessions.add(session)
        return session_view(session)

    async def _source(self, data: StartSessionInput) -> _DaySource | None:
        owner_id = data.ctx.owner_id
        if data.slot_id is not None:
            slot = await self._slots.get(owner_id, data.slot_id)
            if slot is None:
                raise NotFoundError
            program = await self._programs.get(owner_id, slot.program_id)
            if program is None or slot.round_no != program.current_round:
                raise ConflictError(message="Це коло вже закрито")
            if slot.status is not SlotStatus.PENDING:
                raise ConflictError(message="Цей день уже закрито")
            return await self._day(program, slot.day_key, slot.revision_id)
        if data.program_id is None or data.day_key is None:
            return None
        program = await self._programs.get(owner_id, data.program_id)
        if program is None:
            raise NotFoundError
        return await self._day(program, data.day_key, None)

    async def _day(
        self, program: Program, day_key: str, fallback: UUID | None
    ) -> _DaySource:
        if program.id is None:
            raise NotFoundError
        revision = await self._programs.revision(program.id, program.revision_no)
        day = revision.tree().day(day_key)
        if day is None and fallback is not None:
            # why: structural edits apply from the next round, so a day removed
            # in a newer revision is still done as it was when the round opened.
            revision = await self._programs.revision_by_id(fallback)
            day = revision.tree().day(day_key)
        if day is None:
            raise NotFoundError(message="Цього дня немає в програмі")
        return _DaySource(program, revision, day)

    async def _copy_plan(self, session: TrainingSession, source: _DaySource) -> None:
        variants = {
            str(e.id): e for e in await self._exercises.list_all(session.owner_id)
        }
        snapshot_items = []
        for position, item in enumerate(source.day.items):
            exercise = variants[item.variant_id]
            if exercise.id is None:
                raise NotFoundError
            previous = await self._previous.find(
                session.owner_id, exercise.id, session.started_at
            )
            ids = new_set_ids(len(item.sets))
            card = build_item(
                uuid4(),
                exercise,
                position,
                [(sid, row.kind, row) for sid, row in zip(ids, item.sets, strict=True)],
                previous,
            )
            card.template_item_key = item.key
            card.rest_s = item.rest_s
            session.items.append(card)
            snapshot_items.append(
                {
                    "key": item.key,
                    "variant_id": item.variant_id,
                    **exercise.snapshot(),
                    "rest_s": item.rest_s,
                    "planned_time_s": item.planned_time_s,
                    "note": item.note,
                    "alternatives": item.alternatives,
                    "sets": [_snapshot_row(row) for row in item.sets],
                }
            )
        session.plan_snapshot = {
            "schema": SNAPSHOT_SCHEMA,
            "program_name": source.revision.name,
            "revision_no": source.revision.number,
            "day_name": source.day.name,
            "day_note": source.day.note,
            "items": snapshot_items,
        }


def _snapshot_row(row: Any) -> dict[str, Any]:
    view = planned_set_view(row)
    view.pop("load_kg")
    return {**view, "load_g": row.load_g}
