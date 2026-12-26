"""Interactor for the lifecycle of a program and its rounds."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID
from uuid import uuid4

from personal_core.application.interactor import Command
from personal_core.application.session import ICommandSession

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.views.program import next_slot
from gymlog.application.views.program import program_view
from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.program import Slot
from gymlog.domain.enums.training import ProgramState


class ProgramAction(StrEnum):
    """What to do with the program."""

    ACTIVATE = "activate"
    ARCHIVE = "archive"
    NEXT_ROUND = "next_round"
    SKIP_SLOT = "skip_slot"
    UNDO_SKIP = "undo_skip"


@dataclass
class ProgramActionInput:
    """An action with its parameters."""

    ctx: MutationContext
    program_id: UUID
    action: ProgramAction
    slot_id: UUID | None = None


class ProgramActionCommand(Command[ProgramActionInput, dict[str, Any]]):
    """Activate or archive a program, move through its rounds."""

    def __init__(
        self,
        guard: MutationGuard,
        session: ICommandSession,
        programs: IProgramRepository,
        slots: ISlotRepository,
        sessions: ISessionRepository,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._session = session
        self._programs = programs
        self._slots = slots
        self._sessions = sessions

    async def execute(self, input_data: ProgramActionInput) -> dict[str, Any]:
        """Run the action and return the program."""
        return await self._guard.run(input_data.ctx, lambda: self._apply(input_data))

    async def _apply(self, data: ProgramActionInput) -> dict[str, Any]:
        owner_id = data.ctx.owner_id
        program = await self._programs.get(owner_id, data.program_id)
        if program is None:
            raise NotFoundError
        revision = await self._programs.revision(data.program_id, program.revision_no)
        if data.action in {ProgramAction.SKIP_SLOT, ProgramAction.UNDO_SKIP}:
            await self._change_slot(data, program)
            return program_view(program, revision)
        if await self._sessions.get_active(owner_id) is not None:
            raise ConflictError(
                code="session.active",
                message="Спочатку завершіть або скасуйте поточне тренування",
            )
        if data.action is ProgramAction.ACTIVATE:
            await self._activate(program, revision)
        elif data.action is ProgramAction.ARCHIVE:
            program.state = ProgramState.ARCHIVED
        else:
            await self._next_round(program, revision)
        return program_view(program, revision)

    async def _activate(self, program: Program, revision: ProgramRevision) -> None:
        if program.state is ProgramState.ACTIVE:
            raise ConflictError(message="Програма вже активна")
        current = await self._programs.get_active(program.owner_id)
        if current is not None:
            current.state = ProgramState.ARCHIVED
            # why: the partial unique index allows one active program, so the
            # old one must leave that state before the new one enters it.
            await self._session.flush()
        program.state = ProgramState.ACTIVE
        if program.current_round == 0:
            await self._open_round(program, revision)

    async def _next_round(self, program: Program, revision: ProgramRevision) -> None:
        if program.state is not ProgramState.ACTIVE or program.id is None:
            raise ConflictError(message="Програма не активна")
        slots = await self._slots.list_round(program.id, program.current_round)
        if next_slot(slots) is not None:
            raise ConflictError(code="round.open", message="У колі ще є незакриті дні")
        await self._open_round(program, revision)

    async def _open_round(self, program: Program, revision: ProgramRevision) -> None:
        if program.id is None or revision.id is None:
            raise NotFoundError
        program.current_round += 1
        await self._slots.add_many(
            [
                Slot(
                    id=uuid4(),
                    program_id=program.id,
                    revision_id=revision.id,
                    round_no=program.current_round,
                    position=position,
                    day_key=day.key,
                    day_name=day.name,
                )
                for position, day in enumerate(revision.tree().days)
            ]
        )

    async def _change_slot(self, data: ProgramActionInput, program: Program) -> None:
        slot = (
            await self._slots.get(data.ctx.owner_id, data.slot_id)
            if data.slot_id
            else None
        )
        if slot is None or slot.program_id != program.id:
            raise NotFoundError
        if slot.round_no != program.current_round:
            raise ConflictError(message="Це коло вже закрито")
        active = await self._sessions.get_active(data.ctx.owner_id)
        if active is not None and active.slot_id == slot.id:
            raise ConflictError(
                code="session.active", message="Цей день зараз виконується"
            )
        if data.action is ProgramAction.SKIP_SLOT:
            slot.skip()
        else:
            slot.undo_skip()
