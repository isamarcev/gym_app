"""Exercise repository interface."""

from abc import abstractmethod
from collections.abc import Iterable
from typing import Protocol
from uuid import UUID

from gymlog.domain.entities.exercise import Exercise


class IExerciseRepository(Protocol):
    """Interface for the owner's exercises."""

    @abstractmethod
    async def list_all(self, owner_id: UUID) -> list[Exercise]:
        """Return every exercise, archived ones included."""
        ...

    @abstractmethod
    async def get(self, owner_id: UUID, exercise_id: UUID) -> Exercise | None:
        """Return one exercise of the owner."""
        ...

    @abstractmethod
    async def add_many(self, exercises: Iterable[Exercise]) -> None:
        """Persist exercises."""
        ...
