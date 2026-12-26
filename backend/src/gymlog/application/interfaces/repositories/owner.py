"""Owner and login session repository interfaces."""

from abc import abstractmethod
from datetime import datetime
from typing import Protocol
from uuid import UUID

from gymlog.domain.entities.owner import AuthSession
from gymlog.domain.entities.owner import Owner


class IOwnerRepository(Protocol):
    """Interface for owners."""

    @abstractmethod
    async def get(self, owner_id: UUID) -> Owner | None:
        """Return an owner by id."""
        ...

    @abstractmethod
    async def get_by_telegram_id(self, telegram_id: int) -> Owner | None:
        """Return an owner by Telegram id."""
        ...

    @abstractmethod
    async def lock(self, owner_id: UUID) -> Owner:
        """Lock the owner's row: writes of one diary run one at a time."""
        ...

    @abstractmethod
    async def add(self, owner: Owner) -> None:
        """Persist a new owner."""
        ...


class IAuthSessionRepository(Protocol):
    """Interface for login sessions."""

    @abstractmethod
    async def add(self, session: AuthSession) -> None:
        """Persist a new login session."""
        ...

    @abstractmethod
    async def get_by_hash(self, token_hash: str) -> AuthSession | None:
        """Find a login session by the token's hash."""
        ...

    @abstractmethod
    async def remember_exchange(self, digest: str, expires_at: datetime) -> bool:
        """Register signed init data; False when it was already exchanged."""
        ...
