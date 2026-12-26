"""Owner of the diary and its login sessions."""

from dataclasses import dataclass
from dataclasses import field
from datetime import datetime
from typing import Any
from uuid import UUID

from personal_core.domain.entity import UUIDAuditEntity


@dataclass(eq=False)
class Owner(UUIDAuditEntity):
    """The person whose diary it is."""

    telegram_id: int
    full_name: str
    timezone: str
    settings: dict[str, Any] = field(default_factory=dict)


@dataclass(eq=False)
class AuthSession(UUIDAuditEntity):
    """Server-side login session; only the token hash is stored."""

    owner_id: UUID
    token_hash: str
    csrf_token: str
    expires_at: datetime
    revoked_at: datetime | None = None

    def is_valid(self, now: datetime) -> bool:
        """Whether the session still authenticates requests."""
        return self.revoked_at is None and self.expires_at > now
