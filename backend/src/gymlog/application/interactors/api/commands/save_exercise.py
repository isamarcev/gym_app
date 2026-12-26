"""Interactors to create and edit exercises."""

from dataclasses import dataclass
from dataclasses import field
from typing import Any
from uuid import UUID
from uuid import uuid4

from personal_core.application.interactor import Command

from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.views.exercise import exercise_view
from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode


@dataclass
class CreateExerciseInput:
    """A new exercise variant."""

    ctx: MutationContext
    name: str
    mode: LoadMode
    count_mode: CountMode = CountMode.SIMULTANEOUS
    muscle_group: str = "other"
    equipment_key: str = "other"
    aliases: list[str] = field(default_factory=list)
    step_g: int = 2500


class CreateExerciseCommand(Command[CreateExerciseInput, dict[str, Any]]):
    """Add the owner's own exercise."""

    def __init__(self, guard: MutationGuard, exercises: IExerciseRepository) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._exercises = exercises

    async def execute(self, input_data: CreateExerciseInput) -> dict[str, Any]:
        """Create an exercise."""

        async def action() -> dict[str, Any]:
            if not input_data.name.strip():
                raise RequestInvalidError(message="Дайте вправі назву")
            exercise = Exercise(
                id=uuid4(),
                owner_id=input_data.ctx.owner_id,
                name=input_data.name.strip(),
                mode=input_data.mode,
                count_mode=input_data.count_mode,
                muscle_group=input_data.muscle_group,
                equipment_key=input_data.equipment_key,
                aliases=input_data.aliases,
                step_g=input_data.step_g,
            )
            await self._exercises.add_many([exercise])
            return exercise_view(exercise)

        return await self._guard.run(input_data.ctx, action)


@dataclass
class EditExerciseInput:
    """Editable fields; equipment and modes are fixed for a variant."""

    ctx: MutationContext
    exercise_id: UUID
    name: str | None = None
    aliases: list[str] | None = None
    step_g: int | None = None
    archived: bool | None = None


class EditExerciseCommand(Command[EditExerciseInput, dict[str, Any]]):
    """Rename, archive or tune an exercise; past sessions keep their snapshot."""

    def __init__(self, guard: MutationGuard, exercises: IExerciseRepository) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._exercises = exercises

    async def execute(self, input_data: EditExerciseInput) -> dict[str, Any]:
        """Apply the given fields."""

        async def action() -> dict[str, Any]:
            exercise = await self._exercises.get(
                input_data.ctx.owner_id, input_data.exercise_id
            )
            if exercise is None:
                raise NotFoundError
            if input_data.name is not None:
                if not input_data.name.strip():
                    raise RequestInvalidError(message="Дайте вправі назву")
                exercise.name = input_data.name.strip()
            if input_data.aliases is not None:
                exercise.aliases = input_data.aliases
            if input_data.step_g is not None:
                exercise.step_g = input_data.step_g
            if input_data.archived is not None:
                exercise.archived = input_data.archived
            return exercise_view(exercise)

        return await self._guard.run(input_data.ctx, action)
