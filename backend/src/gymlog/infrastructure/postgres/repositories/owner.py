"""Owner and login session repositories."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.owner import IAuthSessionRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.domain.entities.owner import AuthSession
from gymlog.domain.entities.owner import Owner
from gymlog.infrastructure.postgres.repositories.base import SessionRepository
from gymlog.infrastructure.postgres.tables.training import auth_sessions_table
from gymlog.infrastructure.postgres.tables.training import init_data_exchanges_table
from gymlog.infrastructure.postgres.tables.training import owners_table


class OwnerRepository(SessionRepository, IOwnerRepository):
    """Owners in PostgreSQL."""

    async def get(self, owner_id: UUID) -> Owner | None:
        """Return an owner by id."""
        return await self._session.get(Owner, owner_id)

    async def get_by_telegram_id(self, telegram_id: int) -> Owner | None:
        """Return an owner by Telegram id."""
        return await self._session.scalar(
            select(Owner).where(owners_table.c.telegram_id == telegram_id)
        )

    async def lock(self, owner_id: UUID) -> Owner:
        """Lock the owner's row until the end of the transaction."""
        owner = await self._session.scalar(
            select(Owner).where(owners_table.c.id == owner_id).with_for_update()
        )
        if owner is None:
            raise NotFoundError
        return owner

    async def add(self, owner: Owner) -> None:
        """Persist a new owner."""
        self._session.add(owner)
        await self._session.flush()


class AuthSessionRepository(SessionRepository, IAuthSessionRepository):
    """Login sessions in PostgreSQL."""

    async def add(self, session: AuthSession) -> None:
        """Persist a new login session."""
        self._session.add(session)

    async def get_by_hash(self, token_hash: str) -> AuthSession | None:
        """Find a login session by the token's hash."""
        return await self._session.scalar(
            select(AuthSession).where(auth_sessions_table.c.token_hash == token_hash)
        )

    async def remember_exchange(self, digest: str, expires_at: datetime) -> bool:
        """Insert the digest atomically and drop the outdated ones."""
        table = init_data_exchanges_table
        await self._session.execute(
            delete(table).where(table.c.expires_at < func.now())
        )
        inserted = await self._session.scalar(
            insert(table)
            .values(digest=digest, expires_at=expires_at)
            .on_conflict_do_nothing()
            .returning(table.c.digest)
        )
        return inserted is not None
