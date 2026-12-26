"""Interactor to search exercises."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.views.exercise import exercise_view


@dataclass
class ListExercisesInput:
    """Search text over names and synonyms."""

    owner_id: UUID
    q: str = ""
    include_archived: bool = False


class ListExercisesQuery(Query[ListExercisesInput, list[dict[str, Any]]]):
    """Exercises of the owner."""

    def __init__(self, exercises: IExerciseRepository) -> None:
        """Initialize the interactor."""
        self._exercises = exercises

    async def execute(self, input_data: ListExercisesInput) -> list[dict[str, Any]]:
        """Return matches; every word of the query must be present."""
        words = input_data.q.casefold().split()
        found = []
        for exercise in await self._exercises.list_all(input_data.owner_id):
            if exercise.archived and not input_data.include_archived:
                continue
            haystack = " ".join([exercise.name, *exercise.aliases]).casefold()
            if all(word in haystack for word in words):
                found.append(exercise_view(exercise))
        return found
