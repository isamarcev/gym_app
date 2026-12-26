"""Mutation, audit, measurement and import repositories."""

from datetime import date
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy import func
from sqlalchemy import select

from gymlog.application.interfaces.repositories.journal import IAuditRepository
from gymlog.application.interfaces.repositories.journal import IImportRepository
from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.interfaces.repositories.journal import IMutationRepository
from gymlog.domain.entities.journal import AuditRecord
from gymlog.domain.entities.journal import ImportBatch
from gymlog.domain.entities.journal import Measurement
from gymlog.domain.entities.journal import Mutation
from gymlog.infrastructure.postgres.repositories.base import SessionRepository
from gymlog.infrastructure.postgres.tables import training as t


class MutationRepository(SessionRepository, IMutationRepository):
    """Processed writes in PostgreSQL."""

    async def find(self, owner_id: UUID, key: UUID) -> Mutation | None:
        """Return a processed write by its idempotency key."""
        return await self._session.scalar(
            select(Mutation).where(
                t.mutations_table.c.owner_id == owner_id, t.mutations_table.c.key == key
            )
        )

    async def add(self, mutation: Mutation) -> None:
        """Record a processed write."""
        self._session.add(mutation)

    async def forget_before(self, moment: datetime) -> None:
        """Drop records too old to be repeated."""
        table = t.mutations_table
        await self._session.execute(delete(table).where(table.c.created_at < moment))


class AuditRepository(SessionRepository, IAuditRepository):
    """Audit trail in PostgreSQL."""

    async def add(self, record: AuditRecord) -> None:
        """Append a record."""
        self._session.add(record)

    async def list_for(self, owner_id: UUID) -> list[AuditRecord]:
        """Return the owner's records, oldest first."""
        table = t.audit_records_table
        rows = await self._session.scalars(
            select(AuditRecord)
            .where(table.c.owner_id == owner_id)
            .order_by(table.c.created_at)
        )
        return list(rows)


class MeasurementRepository(SessionRepository, IMeasurementRepository):
    """Measurements in PostgreSQL."""

    async def list_between(
        self, owner_id: UUID, since: date | None, until: date | None
    ) -> list[Measurement]:
        """Return measurements of the period, oldest first."""
        table = t.measurements_table
        query = select(Measurement).where(table.c.owner_id == owner_id)
        if since is not None:
            query = query.where(table.c.local_date >= since)
        if until is not None:
            query = query.where(table.c.local_date <= until)
        rows = await self._session.scalars(
            query.order_by(table.c.local_date, table.c.metric_key)
        )
        return list(rows)

    async def add(self, measurement: Measurement) -> None:
        """Persist a measurement."""
        self._session.add(measurement)

    async def delete(self, measurement: Measurement) -> None:
        """Remove a measurement."""
        await self._session.delete(measurement)


class ImportRepository(SessionRepository, IImportRepository):
    """Staged imports in PostgreSQL."""

    async def add(self, batch: ImportBatch) -> None:
        """Persist a batch."""
        self._session.add(batch)

    async def get(self, owner_id: UUID, batch_id: UUID) -> ImportBatch | None:
        """Return a batch of the owner."""
        table = t.import_batches_table
        return await self._session.scalar(
            select(ImportBatch).where(
                table.c.owner_id == owner_id, table.c.id == batch_id
            )
        )

    async def list_all(self, owner_id: UUID) -> list[ImportBatch]:
        """Return the owner's batches, newest first."""
        table = t.import_batches_table
        rows = await self._session.scalars(
            select(ImportBatch)
            .where(table.c.owner_id == owner_id)
            .order_by(table.c.created_at.desc())
        )
        return list(rows)

    async def known_fingerprints(self, owner_id: UUID) -> set[str]:
        """Fingerprints of the rows already in the history."""
        items, sessions = t.session_items_table, t.sessions_table
        rows = await self._session.scalars(
            select(items.c.import_fingerprint)
            .join(sessions, sessions.c.id == items.c.session_id)
            .where(
                sessions.c.owner_id == owner_id, items.c.import_fingerprint.is_not(None)
            )
        )
        return set(rows)

    async def delete_sessions(self, owner_id: UUID, batch_id: UUID) -> int:
        """Remove the sessions a batch created; cards and rows cascade."""
        table = t.sessions_table
        mine = (table.c.owner_id == owner_id, table.c.import_batch_id == batch_id)
        count = await self._session.scalar(
            select(func.count()).select_from(table).where(*mine)
        )
        await self._session.execute(delete(table).where(*mine))
        return count or 0
