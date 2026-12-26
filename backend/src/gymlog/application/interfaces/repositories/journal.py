"""Mutation, audit, measurement and import repository interfaces."""

from abc import abstractmethod
from datetime import date
from datetime import datetime
from typing import Protocol
from uuid import UUID

from gymlog.domain.entities.journal import AuditRecord
from gymlog.domain.entities.journal import ImportBatch
from gymlog.domain.entities.journal import Measurement
from gymlog.domain.entities.journal import Mutation


class IMutationRepository(Protocol):
    """Interface for processed writes."""

    @abstractmethod
    async def find(self, owner_id: UUID, key: UUID) -> Mutation | None:
        """Return a processed write by its idempotency key."""
        ...

    @abstractmethod
    async def add(self, mutation: Mutation) -> None:
        """Record a processed write."""
        ...

    @abstractmethod
    async def forget_before(self, moment: datetime) -> None:
        """Drop records too old to be repeated."""
        ...


class IAuditRepository(Protocol):
    """Interface for the audit trail."""

    @abstractmethod
    async def add(self, record: AuditRecord) -> None:
        """Append a record."""
        ...

    @abstractmethod
    async def list_for(self, owner_id: UUID) -> list[AuditRecord]:
        """Return the owner's records, oldest first."""
        ...


class IMeasurementRepository(Protocol):
    """Interface for body measurements."""

    @abstractmethod
    async def list_between(
        self, owner_id: UUID, since: date | None, until: date | None
    ) -> list[Measurement]:
        """Return measurements of the period, oldest first."""
        ...

    @abstractmethod
    async def add(self, measurement: Measurement) -> None:
        """Persist a measurement."""
        ...

    @abstractmethod
    async def delete(self, measurement: Measurement) -> None:
        """Remove a measurement."""
        ...


class IImportRepository(Protocol):
    """Interface for staged imports."""

    @abstractmethod
    async def add(self, batch: ImportBatch) -> None:
        """Persist a batch."""
        ...

    @abstractmethod
    async def get(self, owner_id: UUID, batch_id: UUID) -> ImportBatch | None:
        """Return a batch of the owner."""
        ...

    @abstractmethod
    async def list_all(self, owner_id: UUID) -> list[ImportBatch]:
        """Return the owner's batches, newest first."""
        ...

    @abstractmethod
    async def known_fingerprints(self, owner_id: UUID) -> set[str]:
        """Fingerprints of the rows already in the history."""
        ...

    @abstractmethod
    async def delete_sessions(self, owner_id: UUID, batch_id: UUID) -> int:
        """Remove the sessions a batch created; returns their number."""
        ...
