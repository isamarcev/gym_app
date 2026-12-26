"""Program and slot repositories."""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import select

from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.program import Slot
from gymlog.domain.enums.training import ProgramState
from gymlog.infrastructure.postgres.repositories.base import SessionRepository
from gymlog.infrastructure.postgres.tables.training import program_revisions_table
from gymlog.infrastructure.postgres.tables.training import programs_table
from gymlog.infrastructure.postgres.tables.training import slots_table


class ProgramRepository(SessionRepository, IProgramRepository):
    """Programs in PostgreSQL."""

    async def list_all(self, owner_id: UUID) -> list[Program]:
        """Return the owner's programs, newest first."""
        rows = await self._session.scalars(
            select(Program)
            .where(programs_table.c.owner_id == owner_id)
            .order_by(programs_table.c.created_at.desc())
        )
        return list(rows)

    async def get(self, owner_id: UUID, program_id: UUID) -> Program | None:
        """Return one program of the owner."""
        return await self._session.scalar(
            select(Program).where(
                programs_table.c.owner_id == owner_id, programs_table.c.id == program_id
            )
        )

    async def get_active(self, owner_id: UUID) -> Program | None:
        """Return the active program."""
        return await self._session.scalar(
            select(Program).where(
                programs_table.c.owner_id == owner_id,
                programs_table.c.state == ProgramState.ACTIVE,
            )
        )

    async def add(self, program: Program, revision: ProgramRevision) -> None:
        """Persist a program with its first revision."""
        self._session.add(program)
        await self._session.flush()
        self._session.add(revision)

    async def add_revision(self, revision: ProgramRevision) -> None:
        """Persist one more revision."""
        self._session.add(revision)

    async def revision(self, program_id: UUID, number: int) -> ProgramRevision:
        """Return a revision by number."""
        table = program_revisions_table
        rows = await self._session.scalars(
            select(ProgramRevision).where(
                table.c.program_id == program_id, table.c.number == number
            )
        )
        return rows.one()

    async def revision_by_id(self, revision_id: UUID) -> ProgramRevision:
        """Return a revision by id."""
        rows = await self._session.scalars(
            select(ProgramRevision).where(program_revisions_table.c.id == revision_id)
        )
        return rows.one()

    async def revisions(self, owner_id: UUID) -> list[ProgramRevision]:
        """Return every revision of every program of the owner."""
        rows = await self._session.scalars(
            select(ProgramRevision)
            .join(
                programs_table,
                programs_table.c.id == program_revisions_table.c.program_id,
            )
            .where(programs_table.c.owner_id == owner_id)
            .order_by(program_revisions_table.c.number)
        )
        return list(rows)


class SlotRepository(SessionRepository, ISlotRepository):
    """Days of rounds in PostgreSQL."""

    async def list_round(self, program_id: UUID, round_no: int) -> list[Slot]:
        """Return the days of a round in order."""
        rows = await self._session.scalars(
            select(Slot)
            .where(
                slots_table.c.program_id == program_id,
                slots_table.c.round_no == round_no,
            )
            .order_by(slots_table.c.position)
        )
        return list(rows)

    async def list_all(self, owner_id: UUID) -> list[Slot]:
        """Return the days of every round of the owner."""
        rows = await self._session.scalars(
            select(Slot)
            .join(programs_table, programs_table.c.id == slots_table.c.program_id)
            .where(programs_table.c.owner_id == owner_id)
            .order_by(
                slots_table.c.program_id, slots_table.c.round_no, slots_table.c.position
            )
        )
        return list(rows)

    async def get(self, owner_id: UUID, slot_id: UUID) -> Slot | None:
        """Return one day of the owner."""
        return await self._session.scalar(
            select(Slot)
            .join(programs_table, programs_table.c.id == slots_table.c.program_id)
            .where(programs_table.c.owner_id == owner_id, slots_table.c.id == slot_id)
        )

    async def add_many(self, slots: Iterable[Slot]) -> None:
        """Persist the days of a new round."""
        self._session.add_all(list(slots))
