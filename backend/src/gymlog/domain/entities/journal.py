"""Measurements, idempotency records, audit trail and import batches."""

from dataclasses import dataclass
from dataclasses import field
from datetime import date
from typing import Any
from uuid import UUID

from personal_core.domain.entity import UUIDAuditEntity


@dataclass(eq=False)
class Measurement(UUIDAuditEntity):
    """One value of one metric on one day (grams or millimetres)."""

    owner_id: UUID
    local_date: date
    metric_key: str
    value_int: int
    unit: str
    note: str | None = None


@dataclass(eq=False)
class Mutation(UUIDAuditEntity):
    """A processed write: its key, request hash and stored response."""

    owner_id: UUID
    key: UUID
    request_hash: str
    response: dict[str, Any]


@dataclass(eq=False)
class AuditRecord(UUIDAuditEntity):
    """Who corrected what and why."""

    owner_id: UUID
    action: str
    subject_id: UUID
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(eq=False)
class ImportBatch(UUIDAuditEntity):
    """Staged content of an old spreadsheet; not history until applied."""

    owner_id: UUID
    filename: str
    file_hash: str
    payload: dict[str, Any]
    status: str = "preview"
