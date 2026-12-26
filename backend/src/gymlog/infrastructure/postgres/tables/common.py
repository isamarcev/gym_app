"""Shared column helpers."""

import datetime
from uuid import uuid4

from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import UUID
from sqlalchemy import Column
from sqlalchemy import ForeignKey


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def id_column() -> Column:
    """Primary key."""
    return Column("id", UUID, default=uuid4, primary_key=True, autoincrement=False)


def audit_columns() -> tuple[Column, Column]:
    """Creation and update moments."""
    return (
        Column("created_at", DateTimeUTC(timezone=True), default=_now, nullable=False),
        Column(
            "updated_at",
            DateTimeUTC(timezone=True),
            default=_now,
            onupdate=_now,
            nullable=False,
        ),
    )


def moment(name: str, *, nullable: bool = False) -> Column:
    """UTC timestamp."""
    return Column(name, DateTimeUTC(timezone=True), nullable=nullable)


def reference(
    name: str, target: str, *, nullable: bool = False, ondelete: str = "RESTRICT"
) -> Column:
    """Foreign key to another table's id."""
    return Column(
        name, UUID, ForeignKey(f"{target}.id", ondelete=ondelete), nullable=nullable
    )
