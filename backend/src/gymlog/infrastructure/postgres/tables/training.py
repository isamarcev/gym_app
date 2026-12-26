"""Tables of the diary and their imperative mapping."""

from enum import StrEnum

from advanced_alchemy.base import orm_registry
from sqlalchemy import UUID
from sqlalchemy import BigInteger
from sqlalchemy import Boolean
from sqlalchemy import CheckConstraint
from sqlalchemy import Column
from sqlalchemy import Date
from sqlalchemy import Index
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Table
from sqlalchemy import Text
from sqlalchemy import UniqueConstraint
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.entities.journal import AuditRecord
from gymlog.domain.entities.journal import ImportBatch
from gymlog.domain.entities.journal import Measurement
from gymlog.domain.entities.journal import Mutation
from gymlog.domain.entities.owner import AuthSession
from gymlog.domain.entities.owner import Owner
from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.program import Slot
from gymlog.domain.entities.session import SessionItem
from gymlog.domain.entities.session import SetEntry
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import ProgramState
from gymlog.domain.enums.training import SessionSource
from gymlog.domain.enums.training import SessionStatus
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus
from gymlog.domain.enums.training import SlotStatus
from gymlog.infrastructure.postgres.tables.common import audit_columns
from gymlog.infrastructure.postgres.tables.common import id_column
from gymlog.infrastructure.postgres.tables.common import moment
from gymlog.infrastructure.postgres.tables.common import reference

metadata = orm_registry.metadata


def _enum(enum: type[StrEnum], name: str) -> ENUM:
    return ENUM(enum, name=name, values_callable=lambda e: [m.value for m in e])


owners_table = Table(
    "owners",
    metadata,
    id_column(),
    Column("telegram_id", BigInteger, nullable=False),
    Column("full_name", String(200), nullable=False),
    Column("timezone", String(64), nullable=False),
    Column("settings", JSONB, nullable=False),
    *audit_columns(),
    UniqueConstraint("telegram_id", name="uq_owners_telegram_id"),
)

auth_sessions_table = Table(
    "auth_sessions",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("token_hash", String(64), nullable=False),
    Column("csrf_token", String(64), nullable=False),
    moment("expires_at"),
    moment("revoked_at", nullable=True),
    *audit_columns(),
    UniqueConstraint("token_hash", name="uq_auth_sessions_token_hash"),
    Index("ix_auth_sessions_owner_id", "owner_id"),
)

# Plain table without an entity: only a replay marker for signed init data.
init_data_exchanges_table = Table(
    "init_data_exchanges",
    metadata,
    Column("digest", String(64), primary_key=True),
    moment("expires_at"),
)

exercises_table = Table(
    "exercises",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("name", String(200), nullable=False),
    Column("mode", _enum(LoadMode, "load_mode"), nullable=False),
    Column("count_mode", _enum(CountMode, "count_mode"), nullable=False),
    Column("muscle_group", String(40), nullable=False),
    Column("equipment_key", String(40), nullable=False),
    Column("aliases", JSONB, nullable=False),
    Column("step_g", Integer, nullable=False),
    Column("catalog_key", String(80), nullable=True),
    Column("archived", Boolean, nullable=False),
    *audit_columns(),
    CheckConstraint("step_g > 0", name="step_positive"),
    UniqueConstraint("owner_id", "catalog_key", name="uq_exercises_owner_catalog_key"),
)

programs_table = Table(
    "programs",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("name", String(200), nullable=False),
    Column("state", _enum(ProgramState, "program_state"), nullable=False),
    Column("revision_no", Integer, nullable=False),
    Column("current_round", Integer, nullable=False),
    *audit_columns(),
    Index("ix_programs_owner_id", "owner_id"),
    Index(
        "uq_programs_one_active",
        "owner_id",
        unique=True,
        postgresql_where=text("state = 'active'"),
    ),
)

program_revisions_table = Table(
    "program_revisions",
    metadata,
    id_column(),
    reference("program_id", "programs", ondelete="CASCADE"),
    Column("number", Integer, nullable=False),
    Column("name", String(200), nullable=False),
    Column("goal", Text, nullable=True),
    Column("starts_on", Date, nullable=True),
    Column("ends_on", Date, nullable=True),
    Column("rounds_target", Integer, nullable=True),
    Column("weekly_target", Integer, nullable=True),
    Column("template", JSONB, nullable=False),
    *audit_columns(),
    UniqueConstraint("program_id", "number", name="uq_program_revisions_number"),
    CheckConstraint("rounds_target > 0", name="rounds_positive"),
    CheckConstraint("weekly_target BETWEEN 1 AND 14", name="weekly_range"),
)

slots_table = Table(
    "slots",
    metadata,
    id_column(),
    reference("program_id", "programs", ondelete="CASCADE"),
    reference("revision_id", "program_revisions", ondelete="CASCADE"),
    Column("round_no", Integer, nullable=False),
    Column("position", Integer, nullable=False),
    Column("day_key", String(64), nullable=False),
    Column("day_name", String(200), nullable=False),
    Column("status", _enum(SlotStatus, "slot_status"), nullable=False),
    Column("session_id", UUID, nullable=True),
    *audit_columns(),
    UniqueConstraint("program_id", "round_no", "day_key", name="uq_slots_round_day"),
)

sessions_table = Table(
    "sessions",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    reference("slot_id", "slots", nullable=True, ondelete="SET NULL"),
    reference("program_id", "programs", nullable=True, ondelete="SET NULL"),
    reference("revision_id", "program_revisions", nullable=True, ondelete="SET NULL"),
    reference("import_batch_id", "import_batches", nullable=True, ondelete="SET NULL"),
    Column("day_key", String(64), nullable=True),
    Column("name", String(200), nullable=False),
    Column("status", _enum(SessionStatus, "session_status"), nullable=False),
    Column("source", _enum(SessionSource, "session_source"), nullable=False),
    moment("started_at"),
    moment("ended_at", nullable=True),
    Column("local_date", Date, nullable=False),
    Column("timezone", String(64), nullable=False),
    Column("plan_snapshot", JSONB, nullable=False),
    Column("note", Text, nullable=True),
    Column("wellbeing", Integer, nullable=True),
    Column("knee_note", Text, nullable=True),
    Column("version", Integer, nullable=False),
    *audit_columns(),
    CheckConstraint("wellbeing BETWEEN 1 AND 5", name="wellbeing_range"),
    Index("ix_sessions_owner_started", "owner_id", "started_at"),
    Index("ix_sessions_owner_date", "owner_id", "local_date"),
    Index(
        "uq_sessions_one_active",
        "owner_id",
        unique=True,
        postgresql_where=text("status = 'active'"),
    ),
)

session_items_table = Table(
    "session_items",
    metadata,
    id_column(),
    reference("session_id", "sessions", ondelete="CASCADE"),
    reference("variant_id", "exercises"),
    Column("exercise", JSONB, nullable=False),
    Column("template_item_key", String(64), nullable=True),
    Column("replaces_item_id", UUID, nullable=True),
    Column("position", Integer, nullable=False),
    Column("rest_s", Integer, nullable=True),
    Column("note", Text, nullable=True),
    Column("previous", JSONB, nullable=True),
    Column("import_fingerprint", String(64), nullable=True),
    *audit_columns(),
    Index("ix_session_items_session_id", "session_id"),
    Index("ix_session_items_variant_id", "variant_id"),
    Index("ix_session_items_import_fingerprint", "import_fingerprint"),
)

set_entries_table = Table(
    "set_entries",
    metadata,
    id_column(),
    reference("item_id", "session_items", ondelete="CASCADE"),
    Column("planned_set_key", String(64), nullable=True),
    Column("position", Integer, nullable=False),
    Column("kind", _enum(SetKind, "set_kind"), nullable=False),
    Column("status", _enum(SetStatus, "set_status"), nullable=False),
    Column("draft", JSONB, nullable=False),
    Column("actual", JSONB(none_as_null=True), nullable=True),
    moment("confirmed_at", nullable=True),
    *audit_columns(),
    CheckConstraint(
        "(status = 'done') = (actual IS NOT NULL)", name="actual_only_when_done"
    ),
    UniqueConstraint("item_id", "planned_set_key", name="uq_set_entries_planned"),
)

measurements_table = Table(
    "measurements",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("local_date", Date, nullable=False),
    Column("metric_key", String(80), nullable=False),
    Column("value_int", Integer, nullable=False),
    Column("unit", String(8), nullable=False),
    Column("note", Text, nullable=True),
    *audit_columns(),
    CheckConstraint("value_int > 0", name="value_positive"),
    UniqueConstraint(
        "owner_id", "local_date", "metric_key", name="uq_measurements_day_metric"
    ),
)

mutations_table = Table(
    "mutations",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("key", UUID, nullable=False),
    Column("request_hash", String(64), nullable=False),
    Column("response", JSONB, nullable=False),
    *audit_columns(),
    UniqueConstraint("owner_id", "key", name="uq_mutations_owner_key"),
    Index("ix_mutations_created_at", "created_at"),
)

audit_records_table = Table(
    "audit_records",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("action", String(40), nullable=False),
    Column("subject_id", UUID, nullable=False),
    Column("details", JSONB, nullable=False),
    *audit_columns(),
    Index("ix_audit_records_owner_id", "owner_id"),
)

import_batches_table = Table(
    "import_batches",
    metadata,
    id_column(),
    reference("owner_id", "owners", ondelete="CASCADE"),
    Column("filename", String(255), nullable=False),
    Column("file_hash", String(64), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("status", String(16), nullable=False),
    *audit_columns(),
    CheckConstraint(
        "status IN ('preview', 'applied', 'reverted')", name="status_known"
    ),
    Index("ix_import_batches_owner_id", "owner_id"),
)

_PLAIN = (
    (Owner, owners_table),
    (AuthSession, auth_sessions_table),
    (Exercise, exercises_table),
    (Program, programs_table),
    (ProgramRevision, program_revisions_table),
    (Slot, slots_table),
    (Measurement, measurements_table),
    (Mutation, mutations_table),
    (AuditRecord, audit_records_table),
    (ImportBatch, import_batches_table),
    (SetEntry, set_entries_table),
)


def map_training_tables() -> None:
    """Map entities to tables; safe to call more than once."""
    if any(m.class_ is Owner for m in orm_registry.mappers):
        return
    for entity, table in _PLAIN:
        orm_registry.map_imperatively(entity, table)
    orm_registry.map_imperatively(
        SessionItem,
        session_items_table,
        properties={
            "sets": relationship(
                SetEntry,
                lazy="selectin",
                cascade="all, delete-orphan",
                order_by=set_entries_table.c.position,
            )
        },
    )
    orm_registry.map_imperatively(
        TrainingSession,
        sessions_table,
        properties={
            "items": relationship(
                SessionItem,
                lazy="selectin",
                cascade="all, delete-orphan",
                order_by=session_items_table.c.position,
            )
        },
    )
