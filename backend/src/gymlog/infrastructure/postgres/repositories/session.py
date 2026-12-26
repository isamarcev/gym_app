"""Training session repository."""

from datetime import date
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy import exists
from sqlalchemy import select
from sqlalchemy import tuple_

from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.enums.training import SessionStatus
from gymlog.domain.enums.training import SetStatus
from gymlog.infrastructure.postgres.repositories.base import SessionRepository
from gymlog.infrastructure.postgres.tables.training import session_items_table as items
from gymlog.infrastructure.postgres.tables.training import sessions_table as sessions
from gymlog.infrastructure.postgres.tables.training import set_entries_table as sets


def _with_results(variant_id: UUID) -> exists:  # type: ignore[valid-type]
    return exists(
        select(sets.c.id)
        .join(items, items.c.id == sets.c.item_id)
        .where(
            items.c.session_id == sessions.c.id,
            items.c.variant_id == variant_id,
            sets.c.status == SetStatus.DONE,
        )
    )


def _finished(
    owner_id: UUID,
    since: date | None,
    until: date | None,
    variant_id: UUID | None,
    program_id: UUID | None,
) -> Select[tuple[TrainingSession]]:
    query = select(TrainingSession).where(
        sessions.c.owner_id == owner_id, sessions.c.status == SessionStatus.FINISHED
    )
    if since is not None:
        query = query.where(sessions.c.local_date >= since)
    if until is not None:
        query = query.where(sessions.c.local_date <= until)
    if variant_id is not None:
        query = query.where(_with_results(variant_id))
    if program_id is not None:
        query = query.where(sessions.c.program_id == program_id)
    return query


class TrainingSessionRepository(SessionRepository, ISessionRepository):
    """Training sessions in PostgreSQL."""

    async def add(self, session: TrainingSession) -> None:
        """Persist a new session with its cards and rows."""
        self._session.add(session)

    async def get(self, owner_id: UUID, session_id: UUID) -> TrainingSession | None:
        """Return one session of the owner."""
        return await self._session.scalar(
            select(TrainingSession).where(
                sessions.c.owner_id == owner_id, sessions.c.id == session_id
            )
        )

    async def get_active(self, owner_id: UUID) -> TrainingSession | None:
        """Return the open session."""
        return await self._session.scalar(
            select(TrainingSession).where(
                sessions.c.owner_id == owner_id,
                sessions.c.status == SessionStatus.ACTIVE,
            )
        )

    async def previous_with(
        self, owner_id: UUID, variant_id: UUID, before: datetime
    ) -> TrainingSession | None:
        """Last finished session before a moment with results of a variant."""
        return await self._session.scalar(
            _finished(owner_id, None, None, variant_id, None)
            .where(sessions.c.started_at < before)
            .order_by(sessions.c.started_at.desc())
            .limit(1)
        )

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
        query = _finished(owner_id, since, until, variant_id, program_id)
        if day_key is not None:
            query = query.where(sessions.c.day_key == day_key)
        rows = await self._session.scalars(query.order_by(sessions.c.started_at))
        return list(rows)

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
        query = _finished(owner_id, since, until, variant_id, program_id)
        if cursor is not None:
            query = query.where(tuple_(sessions.c.started_at, sessions.c.id) < cursor)
        rows = await self._session.scalars(
            query.order_by(sessions.c.started_at.desc(), sessions.c.id.desc()).limit(
                limit
            )
        )
        return list(rows)
