"""Interactors to read programs."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.views.program import program_summary
from gymlog.application.views.program import program_view


class ListProgramsQuery(Query[UUID, list[dict[str, Any]]]):
    """Programs of the owner without their content."""

    def __init__(self, programs: IProgramRepository) -> None:
        """Initialize the interactor."""
        self._programs = programs

    async def execute(self, input_data: UUID) -> list[dict[str, Any]]:
        """Return summaries."""
        revisions = {
            (r.program_id, r.number): r
            for r in await self._programs.revisions(input_data)
        }
        return [
            program_summary(p, revisions[(p.id, p.revision_no)])
            for p in await self._programs.list_all(input_data)
            if p.id is not None
        ]


@dataclass
class GetProgramInput:
    """Program and, optionally, one of its past revisions."""

    owner_id: UUID
    program_id: UUID
    revision_no: int | None = None


class GetProgramQuery(Query[GetProgramInput, dict[str, Any]]):
    """Full program."""

    def __init__(self, programs: IProgramRepository) -> None:
        """Initialize the interactor."""
        self._programs = programs

    async def execute(self, input_data: GetProgramInput) -> dict[str, Any]:
        """Return the program with its content."""
        program = await self._programs.get(input_data.owner_id, input_data.program_id)
        if program is None:
            raise NotFoundError
        number = input_data.revision_no or program.revision_no
        if not 0 < number <= program.revision_no:
            raise NotFoundError
        revision = await self._programs.revision(input_data.program_id, number)
        return {**program_view(program, revision), "revision_no": number}
