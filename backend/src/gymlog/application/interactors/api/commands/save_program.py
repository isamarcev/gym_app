"""Interactors to create a program and publish its revisions."""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID
from uuid import uuid4

from personal_core.application.interactor import Command

from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.exception import VersionConflictError
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.services.template_resolver import DayDraft
from gymlog.application.services.template_resolver import TemplateResolver
from gymlog.application.views.program import program_view
from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision


@dataclass
class ProgramDraft:
    """Full content of a program."""

    name: str
    days: list[DayDraft]
    goal: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    rounds_target: int | None = None
    weekly_target: int | None = None

    def check(self) -> None:
        """Validate the header fields."""
        if not self.name.strip():
            raise RequestInvalidError(message="Дайте програмі назву")
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise RequestInvalidError(message="Дата кінця раніша за дату початку")


@dataclass
class CreateProgramInput:
    """A new draft."""

    ctx: MutationContext
    draft: ProgramDraft


class CreateProgramCommand(Command[CreateProgramInput, dict[str, Any]]):
    """Create a draft program."""

    def __init__(
        self,
        guard: MutationGuard,
        programs: IProgramRepository,
        resolver: TemplateResolver,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._programs = programs
        self._resolver = resolver

    async def execute(self, input_data: CreateProgramInput) -> dict[str, Any]:
        """Validate and store the draft."""
        draft = input_data.draft

        async def action() -> dict[str, Any]:
            draft.check()
            owner_id = input_data.ctx.owner_id
            template = await self._resolver.resolve(owner_id, draft.days)
            program = Program(id=uuid4(), owner_id=owner_id, name=draft.name.strip())
            revision = build_revision(program, 1, draft, template.to_dict())
            await self._programs.add(program, revision)
            return program_view(program, revision)

        return await self._guard.run(input_data.ctx, action)


@dataclass
class PublishRevisionInput:
    """New full content based on a known revision."""

    ctx: MutationContext
    program_id: UUID
    base_revision: int
    draft: ProgramDraft


class PublishRevisionCommand(Command[PublishRevisionInput, dict[str, Any]]):
    """Publish the next revision; open sessions and history keep theirs."""

    def __init__(
        self,
        guard: MutationGuard,
        programs: IProgramRepository,
        resolver: TemplateResolver,
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._programs = programs
        self._resolver = resolver

    async def execute(self, input_data: PublishRevisionInput) -> dict[str, Any]:
        """Validate and publish."""
        draft = input_data.draft

        async def action() -> dict[str, Any]:
            draft.check()
            owner_id = input_data.ctx.owner_id
            program = await self._programs.get(owner_id, input_data.program_id)
            if program is None:
                raise NotFoundError
            if program.revision_no != input_data.base_revision:
                raise VersionConflictError(
                    message="Програму вже змінено в іншому вікні",
                    details={"current": program.revision_no},
                )
            template = await self._resolver.resolve(owner_id, draft.days)
            program.revision_no += 1
            program.name = draft.name.strip()
            revision = build_revision(
                program, program.revision_no, draft, template.to_dict()
            )
            await self._programs.add_revision(revision)
            return program_view(program, revision)

        return await self._guard.run(input_data.ctx, action)


def build_revision(
    program: Program, number: int, draft: ProgramDraft, template: dict[str, Any]
) -> ProgramRevision:
    """Assemble a revision entity."""
    if program.id is None:
        raise NotFoundError
    return ProgramRevision(
        id=uuid4(),
        program_id=program.id,
        number=number,
        name=draft.name.strip(),
        template=template,
        goal=draft.goal,
        starts_on=draft.starts_on,
        ends_on=draft.ends_on,
        rounds_target=draft.rounds_target,
        weekly_target=draft.weekly_target,
    )
