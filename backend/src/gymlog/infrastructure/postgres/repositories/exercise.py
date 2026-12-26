"""Exercise repository."""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import select

from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.domain.entities.exercise import Exercise
from gymlog.infrastructure.postgres.repositories.base import SessionRepository
from gymlog.infrastructure.postgres.tables.training import exercises_table


class ExerciseRepository(SessionRepository, IExerciseRepository):
    """Exercises in PostgreSQL."""

    async def list_all(self, owner_id: UUID) -> list[Exercise]:
        """Return every exercise by name."""
        rows = await self._session.scalars(
            select(Exercise)
            .where(exercises_table.c.owner_id == owner_id)
            .order_by(exercises_table.c.name, exercises_table.c.id)
        )
        return list(rows)

    async def get(self, owner_id: UUID, exercise_id: UUID) -> Exercise | None:
        """Return one exercise of the owner."""
        return await self._session.scalar(
            select(Exercise).where(
                exercises_table.c.owner_id == owner_id,
                exercises_table.c.id == exercise_id,
            )
        )

    async def add_many(self, exercises: Iterable[Exercise]) -> None:
        """Persist exercises; flushed, as sessions reference them by id."""
        self._session.add_all(list(exercises))
        await self._session.flush()
