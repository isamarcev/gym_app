"""Training session aggregate: every state change of a workout lives here."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING
from typing import Any
from uuid import uuid4

from personal_core.domain.entity import UUIDAuditEntity

from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SessionSource
from gymlog.domain.enums.training import SessionStatus
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus
from gymlog.domain.exceptions.training import ItemNotFoundError
from gymlog.domain.exceptions.training import TransitionError
from gymlog.domain.results import SetResult
from gymlog.domain.results import prefill
from gymlog.domain.template import PlannedSet

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import date
    from datetime import datetime
    from uuid import UUID

    from gymlog.domain.entities.exercise import Exercise

SNAPSHOT_SCHEMA = 1


@dataclass(eq=False)
class SetEntry(UUIDAuditEntity):
    """One row of the workout: the draft and, once confirmed, the fact."""

    position: int
    kind: SetKind
    item_id: UUID | None = None
    planned_set_key: str | None = None
    status: SetStatus = SetStatus.PENDING
    draft: dict[str, Any] = field(default_factory=dict)
    actual: dict[str, Any] | None = None
    confirmed_at: datetime | None = None

    @property
    def result(self) -> SetResult | None:
        """Typed fact, if the row is done."""
        return SetResult.from_dict(self.actual) if self.actual is not None else None


@dataclass(eq=False)
class SessionItem(UUIDAuditEntity):
    """An exercise card of the workout."""

    variant_id: UUID
    exercise: dict[str, Any]
    position: int
    session_id: UUID | None = None
    template_item_key: str | None = None
    replaces_item_id: UUID | None = None
    rest_s: int | None = None
    note: str | None = None
    previous: dict[str, Any] | None = None
    import_fingerprint: str | None = None
    sets: list[SetEntry] = field(default_factory=list)

    @property
    def mode(self) -> LoadMode:
        """Load mode frozen at the start."""
        return LoadMode(self.exercise["mode"])

    def ordered_sets(self) -> list[SetEntry]:
        """Rows in display order."""
        return sorted(self.sets, key=lambda s: s.position)

    def previous_result(self, kind: SetKind, index: int) -> SetResult | None:
        """Row with the same number within the same kind; never a neighbour."""
        rows = [
            r for r in (self.previous or {}).get("sets", []) if r["kind"] == kind.value
        ]
        return SetResult.from_dict(rows[index]) if index < len(rows) else None


@dataclass(eq=False)
class TrainingSession(UUIDAuditEntity):
    """A workout with an immutable snapshot of its plan."""

    owner_id: UUID
    started_at: datetime
    local_date: date
    timezone: str
    name: str
    plan_snapshot: dict[str, Any]
    slot_id: UUID | None = None
    program_id: UUID | None = None
    revision_id: UUID | None = None
    day_key: str | None = None
    status: SessionStatus = SessionStatus.ACTIVE
    source: SessionSource = SessionSource.APP
    import_batch_id: UUID | None = None
    ended_at: datetime | None = None
    note: str | None = None
    wellbeing: int | None = None
    knee_note: str | None = None
    version: int = 1
    items: list[SessionItem] = field(default_factory=list)

    # ---- lookup

    def ordered_items(self) -> list[SessionItem]:
        """Cards in display order."""
        return sorted(self.items, key=lambda i: i.position)

    def find_item(self, item_id: UUID) -> SessionItem:
        """Card by id."""
        item = next((i for i in self.items if i.id == item_id), None)
        if item is None:
            raise ItemNotFoundError
        return item

    def find_set(self, set_id: UUID) -> tuple[SessionItem, SetEntry]:
        """Row by id together with its card."""
        for item in self.items:
            for row in item.sets:
                if row.id == set_id:
                    return item, row
        raise ItemNotFoundError

    def all_sets(self) -> list[SetEntry]:
        """Every row of every card."""
        return [row for item in self.ordered_items() for row in item.ordered_sets()]

    def _require_active(self) -> None:
        if self.status is not SessionStatus.ACTIVE:
            raise TransitionError(message="Тренування вже закрите")

    def _bump(self) -> None:
        self.version += 1

    # ---- rows

    def edit_draft(self, set_id: UUID, draft: SetResult) -> None:
        """Keep typed but unconfirmed values; anything goes, it is not a fact."""
        self._require_active()
        _, row = self.find_set(set_id)
        if row.status is not SetStatus.PENDING:
            raise TransitionError(message="Спочатку скасуйте цей підхід")
        row.draft = {**draft.to_dict(), "load_source": None, "reps_source": None}
        self._bump()

    def confirm_set(self, set_id: UUID, actual: SetResult, now: datetime) -> None:
        """Turn a pending row into a fact with exactly the shown values."""
        self._require_active()
        item, row = self.find_set(set_id)
        if row.status is not SetStatus.PENDING:
            raise TransitionError(message="Цей підхід уже закрито")
        actual.validate(item.mode)
        row.actual = actual.to_dict()
        row.status = SetStatus.DONE
        row.confirmed_at = now
        self._bump()

    def undo_set(self, set_id: UUID) -> None:
        """Return a done or skipped row to pending; the input is kept as a draft."""
        self._require_active()
        _, row = self.find_set(set_id)
        if row.status not in {SetStatus.DONE, SetStatus.SKIPPED}:
            raise TransitionError(message="Цей підхід не можна повернути")
        if row.actual is not None:
            row.draft = {**row.actual, "load_source": None, "reps_source": None}
        row.actual = None
        row.confirmed_at = None
        row.status = SetStatus.PENDING
        self._bump()

    def skip_set(self, set_id: UUID) -> None:
        """Close a pending row without a result."""
        self._require_active()
        _, row = self.find_set(set_id)
        if row.status is not SetStatus.PENDING:
            raise TransitionError(message="Цей підхід уже закрито")
        row.status = SetStatus.SKIPPED
        self._bump()

    def add_set(
        self, item_id: UUID, set_id: UUID, kind: SetKind, draft: SetResult
    ) -> None:
        """Append an extra row that was not in the plan."""
        self._require_active()
        item = self.find_item(item_id)
        self._require_new_id(set_id)
        if (item.mode is LoadMode.CARDIO) != (kind is SetKind.CARDIO):
            raise TransitionError(message="Тип підходу не відповідає вправі")
        position = max((s.position for s in item.sets), default=-1) + 1
        item.sets.append(
            SetEntry(
                id=set_id,
                position=position,
                kind=kind,
                draft={**draft.to_dict(), "load_source": None, "reps_source": None},
            )
        )
        self._bump()

    # ---- cards

    def add_item(
        self,
        item_id: UUID,
        exercise: Exercise,
        set_ids: Sequence[UUID],
        previous: dict[str, Any] | None,
    ) -> SessionItem:
        """Add an exercise that was not in the plan."""
        self._require_active()
        position = max((i.position for i in self.items), default=-1) + 1
        kind = SetKind.CARDIO if exercise.mode is LoadMode.CARDIO else SetKind.WORK
        item = self._new_item(
            item_id,
            exercise,
            position,
            [(sid, kind, None) for sid in set_ids],
            previous,
        )
        self._bump()
        return item

    def replace_item(
        self,
        item_id: UUID,
        new_item_id: UUID,
        exercise: Exercise,
        set_ids: Sequence[UUID],
        previous: dict[str, Any] | None,
    ) -> SessionItem:
        """Swap the exercise: done rows stay, the rest moves to a new card.

        The weight is never carried over; the reps goal is, when both
        exercises are counted in the same measure. The program is untouched.
        """
        self._require_active()
        old = self.find_item(item_id)
        if old.variant_id == exercise.id:
            raise TransitionError(message="Оберіть іншу вправу")
        remaining = [s for s in old.ordered_sets() if s.status is SetStatus.PENDING]
        if not remaining:
            raise TransitionError(message="У вправі не лишилося відкритих підходів")
        if len(set_ids) != len(remaining):
            raise TransitionError(
                message="Кількість підходів змінилася, спробуйте ще раз"
            )
        same_measure = (
            not old.mode.is_time_based and not exercise.mode.is_time_based
        ) or old.mode is exercise.mode
        planned = self.planned_sets()
        rows: list[tuple[UUID, SetKind, PlannedSet | None]] = []
        for set_id, row in zip(set_ids, remaining, strict=True):
            row.status = SetStatus.REPLACED
            kind = _kind_for(exercise.mode, row.kind)
            goal = planned.get(row.planned_set_key or "")
            rows.append((set_id, kind, _goal_only(goal) if same_measure else None))
        for item in self.items:
            if item.position > old.position:
                item.position += 1
        new = self._new_item(new_item_id, exercise, old.position + 1, rows, previous)
        new.replaces_item_id = old.id
        new.rest_s = old.rest_s
        self._bump()
        return new

    def reorder_items(self, item_ids: Sequence[UUID]) -> None:
        """Set the order of the cards."""
        self._require_active()
        if {i.id for i in self.items} != set(item_ids) or len(item_ids) != len(
            self.items
        ):
            raise TransitionError(message="Список вправ змінився, оновіть екран")
        for position, item_id in enumerate(item_ids):
            self.find_item(item_id).position = position
        self._bump()

    def edit_note(self, item_id: UUID | None, note: str | None) -> None:
        """Set the note of a card or of the whole session."""
        self._require_active()
        if item_id is None:
            self.note = note
        else:
            self.find_item(item_id).note = note
        self._bump()

    # ---- closing

    def finish(
        self,
        now: datetime,
        *,
        skip_remaining: bool,
        note: str | None = None,
        wellbeing: int | None = None,
        knee_note: str | None = None,
    ) -> None:
        """Close the workout; open rows need an explicit decision."""
        self._require_active()
        rows = self.all_sets()
        if not any(r.status is SetStatus.DONE for r in rows):
            raise TransitionError(
                code="session.empty",
                message="Немає жодного виконаного підходу — тренування можна лише скасувати",
            )
        pending = [r for r in rows if r.status is SetStatus.PENDING]
        if pending and not skip_remaining:
            raise TransitionError(
                code="session.has_pending",
                message="Є незакриті підходи",
                details={"pending": len(pending)},
            )
        for row in pending:
            row.status = SetStatus.SKIPPED
        self.status = SessionStatus.FINISHED
        self.ended_at = now
        self.note = note if note is not None else self.note
        self.wellbeing = wellbeing
        self.knee_note = knee_note
        self._bump()

    def cancel(self, now: datetime) -> None:
        """Drop the workout; the day of the round stays open."""
        self._require_active()
        self.status = SessionStatus.CANCELED
        self.ended_at = now
        self._bump()

    def correct_result(
        self, set_id: UUID, actual: SetResult, now: datetime
    ) -> dict[str, Any]:
        """Fix a fact after the finish; returns before/after for the audit."""
        if self.status is not SessionStatus.FINISHED:
            raise TransitionError(message="Виправляти можна лише завершене тренування")
        item, row = self.find_set(set_id)
        if row.status not in {SetStatus.DONE, SetStatus.SKIPPED}:
            raise TransitionError(message="Цей підхід не можна виправити")
        actual.validate(item.mode)
        change = {"before": row.actual, "after": actual.to_dict()}
        row.actual = actual.to_dict()
        row.status = SetStatus.DONE
        row.confirmed_at = row.confirmed_at or now
        self._bump()
        return change

    # ---- plan snapshot

    def planned_sets(self) -> dict[str, PlannedSet]:
        """Planned rows of the snapshot by key."""
        return {
            row["key"]: PlannedSet(**{**row, "kind": SetKind(row["kind"])})
            for item in self.plan_snapshot.get("items", [])
            for row in item["sets"]
        }

    # ---- helpers

    def _require_new_id(self, new_id: UUID) -> None:
        known = {i.id for i in self.items} | {s.id for i in self.items for s in i.sets}
        if new_id in known:
            raise TransitionError(message="Такий елемент уже є")

    def _new_item(
        self,
        item_id: UUID,
        exercise: Exercise,
        position: int,
        rows: Sequence[tuple[UUID, SetKind, PlannedSet | None]],
        previous: dict[str, Any] | None,
    ) -> SessionItem:
        for new_id in (item_id, *(r[0] for r in rows)):
            self._require_new_id(new_id)
        item = build_item(item_id, exercise, position, rows, previous)
        self.items.append(item)
        return item


def build_item(
    item_id: UUID,
    exercise: Exercise,
    position: int,
    rows: Sequence[tuple[UUID, SetKind, PlannedSet | None]],
    previous: dict[str, Any] | None,
) -> SessionItem:
    """Assemble a card with prefilled rows."""
    if exercise.id is None:
        raise ItemNotFoundError
    item = SessionItem(
        id=item_id,
        variant_id=exercise.id,
        exercise=exercise.snapshot(),
        position=position,
        previous=previous,
    )
    seen: dict[SetKind, int] = {}
    for index, (set_id, kind, planned) in enumerate(rows):
        number = seen.get(kind, 0)
        seen[kind] = number + 1
        item.sets.append(
            SetEntry(
                id=set_id,
                position=index,
                kind=kind,
                planned_set_key=planned.key if planned and planned.key else None,
                draft=prefill(
                    planned, item.previous_result(kind, number), exercise.mode
                ),
            )
        )
    return item


def new_set_ids(count: int) -> list[UUID]:
    """Fresh ids for server-created rows."""
    return [uuid4() for _ in range(count)]


def _goal_only(planned: PlannedSet | None) -> PlannedSet | None:
    """Reps/time goal without the weight and without the original key."""
    if planned is None:
        return None
    return PlannedSet(
        kind=planned.kind,
        reps_min=planned.reps_min,
        reps_max=planned.reps_max,
        reps_target=planned.reps_target,
        seconds=planned.seconds,
        key="",
    )


def _kind_for(mode: LoadMode, kind: SetKind) -> SetKind:
    if mode is LoadMode.CARDIO:
        return SetKind.CARDIO
    return SetKind.WORK if kind is SetKind.CARDIO else kind
