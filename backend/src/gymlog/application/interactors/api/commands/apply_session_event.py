"""Interactor to change a workout with one typed event."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Command

from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.exception import VersionConflictError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IAuditRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.services import session_events as ev
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.services.previous_results import PreviousResults
from gymlog.application.views.session import session_view
from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.entities.journal import AuditRecord
from gymlog.domain.entities.session import TrainingSession


@dataclass
class ApplySessionEventInput:
    """An event and the version it was made against."""

    ctx: MutationContext
    session_id: UUID
    expected_version: int
    event: ev.SessionEvent


class ApplySessionEventCommand(Command[ApplySessionEventInput, dict[str, Any]]):
    """Apply an event if the client saw the latest version."""

    def __init__(
        self,
        guard: MutationGuard,
        clock: IClock,
        sessions: ISessionRepository,
        slots: ISlotRepository,
        exercises: IExerciseRepository,
        audit: IAuditRepository,
        previous: PreviousResults,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._clock = clock
        self._sessions = sessions
        self._slots = slots
        self._exercises = exercises
        self._audit = audit
        self._previous = previous

    async def execute(self, input_data: ApplySessionEventInput) -> dict[str, Any]:
        """Apply the event and return the whole session."""

        async def action() -> dict[str, Any]:
            session = await self._sessions.get(
                input_data.ctx.owner_id, input_data.session_id
            )
            if session is None:
                raise NotFoundError
            if session.version != input_data.expected_version:
                raise VersionConflictError(details={"current": session.version})
            await self._dispatch(session, input_data.event)
            return session_view(session)

        return await self._guard.run(input_data.ctx, action)

    async def _dispatch(  # noqa: C901 -- one flat branch per event type
        self, session: TrainingSession, event: ev.SessionEvent
    ) -> None:
        now = self._clock.now()
        match event:
            case ev.EditDraft():
                session.edit_draft(event.set_id, event.draft)
            case ev.ConfirmSet():
                session.confirm_set(event.set_id, event.actual, now)
            case ev.UndoSet():
                session.undo_set(event.set_id)
            case ev.SkipSet():
                session.skip_set(event.set_id)
            case ev.AddSet():
                session.add_set(event.item_id, event.set_id, event.kind, event.draft)
            case ev.AddItem():
                exercise, previous = await self._exercise(session, event.variant_id)
                session.add_item(event.item_id, exercise, event.set_ids, previous)
            case ev.ReplaceItem():
                exercise, previous = await self._exercise(session, event.variant_id)
                session.replace_item(
                    event.item_id,
                    event.new_item_id,
                    exercise,
                    event.set_ids,
                    previous,
                )
            case ev.ReorderItems():
                session.reorder_items(event.item_ids)
            case ev.EditNote():
                session.edit_note(event.item_id, event.note)
            case ev.Finish():
                await self._finish(session, event)
            case ev.Cancel():
                session.cancel(now)
            case ev.CorrectResult():
                await self._correct(session, event)

    async def _exercise(
        self, session: TrainingSession, variant_id: UUID
    ) -> tuple[Exercise, dict[str, Any] | None]:
        exercise = await self._exercises.get(session.owner_id, variant_id)
        if exercise is None:
            raise NotFoundError(message="Вправу не знайдено")
        previous = await self._previous.find(
            session.owner_id, variant_id, session.started_at
        )
        return exercise, previous

    async def _finish(self, session: TrainingSession, event: ev.Finish) -> None:
        session.finish(
            self._clock.now(),
            skip_remaining=event.skip_remaining,
            note=event.note,
            wellbeing=event.wellbeing,
            knee_note=event.knee_note,
        )
        if session.slot_id is None or session.id is None:
            return
        slot = await self._slots.get(session.owner_id, session.slot_id)
        if slot is not None:
            slot.complete(session.id)

    async def _correct(self, session: TrainingSession, event: ev.CorrectResult) -> None:
        if not event.reason.strip():
            raise RequestInvalidError(message="Вкажіть причину виправлення")
        change = session.correct_result(event.set_id, event.actual, self._clock.now())
        await self._audit.add(
            AuditRecord(
                owner_id=session.owner_id,
                action="correct_result",
                subject_id=event.set_id,
                details={
                    "actor": "owner",
                    "session_id": str(session.id),
                    "reason": event.reason.strip(),
                    **change,
                },
            )
        )
