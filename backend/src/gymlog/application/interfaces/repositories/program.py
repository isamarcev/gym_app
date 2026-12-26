"""Program repository interface."""

from abc import abstractmethod
from collections.abc import Iterable
from typing import Protocol
from uuid import UUID

from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.program import Slot


class IProgramRepository(Protocol):
    """Interface for programs and their revisions."""

    @abstractmethod
    async def list_all(self, owner_id: UUID) -> list[Program]:
        """Return the owner's programs, newest first."""
        ...

    @abstractmethod
    async def get(self, owner_id: UUID, program_id: UUID) -> Program | None:
        """Return one program of the owner."""
        ...

    @abstractmethod
    async def get_active(self, owner_id: UUID) -> Program | None:
        """Return the active program."""
        ...

    @abstractmethod
    async def add(self, program: Program, revision: ProgramRevision) -> None:
        """Persist a program with its first revision."""
        ...

    @abstractmethod
    async def add_revision(self, revision: ProgramRevision) -> None:
        """Persist one more revision."""
        ...

    @abstractmethod
    async def revision(self, program_id: UUID, number: int) -> ProgramRevision:
        """Return a revision by number."""
        ...

    @abstractmethod
    async def revision_by_id(self, revision_id: UUID) -> ProgramRevision:
        """Return a revision by id."""
        ...

    @abstractmethod
    async def revisions(self, owner_id: UUID) -> list[ProgramRevision]:
        """Return every revision of every program of the owner."""
        ...


class ISlotRepository(Protocol):
    """Interface for the days of rounds."""

    @abstractmethod
    async def list_round(self, program_id: UUID, round_no: int) -> list[Slot]:
        """Return the days of a round in order."""
        ...

    @abstractmethod
    async def list_all(self, owner_id: UUID) -> list[Slot]:
        """Return the days of every round of the owner."""
        ...

    @abstractmethod
    async def get(self, owner_id: UUID, slot_id: UUID) -> Slot | None:
        """Return one day of the owner."""
        ...

    @abstractmethod
    async def add_many(self, slots: Iterable[Slot]) -> None:
        """Persist the days of a new round."""
        ...
