"""Login sessions."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime
from datetime import timedelta
from uuid import UUID
from uuid import uuid4

from gymlog.application.interfaces.catalog import IExerciseCatalog
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IMutationRepository
from gymlog.application.interfaces.repositories.owner import IAuthSessionRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.entities.owner import AuthSession
from gymlog.domain.entities.owner import Owner

MUTATION_TTL = timedelta(days=30)


@dataclass(frozen=True)
class AccessConfig:
    """Who may log in and for how long."""

    allowed_telegram_id: int | None
    timezone: str
    session_ttl: timedelta = timedelta(hours=12)


@dataclass(frozen=True)
class Actor:
    """The authenticated owner of the request."""

    owner_id: UUID
    csrf_token: str
    token_hash: str
    timezone: str


@dataclass(frozen=True)
class IssuedSession:
    """A fresh login: the raw token leaves the server only in the cookie."""

    token: str
    csrf_token: str
    max_age: int


def hash_token(token: str) -> str:
    """Hash a session token for storage and lookup."""
    return hashlib.sha256(token.encode()).hexdigest()


class AccessService:
    """Creates owners on first login and issues login sessions."""

    def __init__(
        self,
        config: AccessConfig,
        owners: IOwnerRepository,
        sessions: IAuthSessionRepository,
        exercises: IExerciseRepository,
        catalog: IExerciseCatalog,
        mutations: IMutationRepository,
    ) -> None:
        """Initialize the service."""
        self._config = config
        self._owners = owners
        self._sessions = sessions
        self._exercises = exercises
        self._catalog = catalog
        self._mutations = mutations

    async def issue(
        self, telegram_id: int, full_name: str, now: datetime
    ) -> IssuedSession:
        """Log the person in, creating the diary on the first visit."""
        owner = await self._owners.get_by_telegram_id(telegram_id)
        if owner is None:
            owner = Owner(
                id=uuid4(),
                telegram_id=telegram_id,
                full_name=full_name,
                timezone=self._config.timezone,
            )
            await self._owners.add(owner)
        owner_id = owner.id
        if owner_id is None:
            msg = "owner has no id"
            raise RuntimeError(msg)
        await self._sync_catalog(owner_id)
        # why: each record holds a full response, so the journal of repeats
        # would outgrow the diary itself.
        await self._mutations.forget_before(now - MUTATION_TTL)
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(24)
        await self._sessions.add(
            AuthSession(
                owner_id=owner_id,
                token_hash=hash_token(token),
                csrf_token=csrf,
                expires_at=now + self._config.session_ttl,
            )
        )
        return IssuedSession(token, csrf, int(self._config.session_ttl.total_seconds()))

    async def _sync_catalog(self, owner_id: UUID) -> None:
        """Copy catalog exercises the owner does not have yet."""
        known = {e.catalog_key for e in await self._exercises.list_all(owner_id)}
        await self._exercises.add_many(
            Exercise(
                id=uuid4(),
                owner_id=owner_id,
                name=entry.name,
                mode=entry.mode,
                count_mode=entry.count_mode,
                muscle_group=entry.muscle_group,
                equipment_key=entry.equipment_key,
                aliases=list(entry.aliases),
                step_g=entry.step_g,
                catalog_key=entry.key,
            )
            for entry in self._catalog.entries()
            if entry.key not in known
        )
