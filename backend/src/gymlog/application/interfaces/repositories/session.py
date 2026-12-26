"""Training session repository interface."""

from abc import abstractmethod
from datetime import date
from datetime import datetime
from typing import Protocol
from uuid import UUID

from gymlog.domain.entities.session import TrainingSession


class ISessionRepository(Protocol):
    """Interface for training sessions."""

    @abstractmethod
    async def add(self, session: TrainingSession) -> None:
        """Persist a new session with its cards and rows."""
        ...

    @abstractmethod
    async def get(self, owner_id: UUID, session_id: UUID) -> TrainingSession | None:
        """Return one session of the owner."""
        ...

    @abstractmethod
    async def get_active(self, owner_id: UUID) -> TrainingSession | None:
        """Return the open session."""
        ...

    @abstractmethod
    async def previous_with(
        self, owner_id: UUID, variant_id: UUID, before: datetime
    ) -> TrainingSession | None:
        """Last finished session before a moment with results of a variant."""
        ...

    @abstractmethod
    async def finished(
        self,
        owner_id: UUID,
        since: date | None = None,
        until: date | None = None,
        variant_id: UUID | None = None,
        program_id: UUID | None = None,
        day_key: str | None = None,
    ) -> list[TrainingSession]:
        """Return finished sessions of the period, oldest first."""
        ...

    @abstractmethod
    async def page(
        self,
        owner_id: UUID,
        since: date | None,
        until: date | None,
        variant_id: UUID | None,
        program_id: UUID | None,
        cursor: tuple[datetime, UUID] | None,
        limit: int,
    ) -> list[TrainingSession]:
        """Return finished sessions, newest first, after the cursor."""
        ...
