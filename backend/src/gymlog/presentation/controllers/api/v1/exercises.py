"""Exercise routes."""

from typing import Annotated
from typing import Literal
from uuid import UUID

from dishka.integrations.fastapi import FromDishka
from fastapi import status
from personal_core.presentation.responses import ResponseDTO
from personal_core.presentation.responses import ResponseStruct
from personal_core.presentation.router import AppRouter
from pydantic import AliasChoices
from pydantic import BeforeValidator
from pydantic import Field

from gymlog.application.exception import NotFoundError
from gymlog.application.interactors.api.commands.save_exercise import (
    CreateExerciseCommand,
)
from gymlog.application.interactors.api.commands.save_exercise import (
    CreateExerciseInput,
)
from gymlog.application.interactors.api.commands.save_exercise import (
    EditExerciseCommand,
)
from gymlog.application.interactors.api.commands.save_exercise import EditExerciseInput
from gymlog.application.interactors.api.queries.list_exercises import ListExercisesInput
from gymlog.application.interactors.api.queries.list_exercises import ListExercisesQuery
from gymlog.application.services.access import Actor
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.units import kg_to_g
from gymlog.presentation.auth import IdempotencyKey
from gymlog.presentation.controllers.api.v1.fields import ExerciseDTO
from gymlog.presentation.controllers.api.v1.fields import Name
from gymlog.presentation.controllers.api.v1.fields import RequestDTO

exercises_router = AppRouter(tags=["Exercises"], prefix="/exercises")

Aliases = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=100)]], Field(max_length=20)
]
_STEP_ALIAS = AliasChoices("stepKg", "step_kg")
_Step = Annotated[
    int, BeforeValidator(kg_to_g, json_schema_input_type=str), Field(gt=0)
]
MuscleGroup = Literal[
    "chest", "back", "legs", "glutes", "shoulders", "biceps", "triceps", "core",
    "cardio", "full_body", "other",
]  # fmt: skip
Equipment = Literal[
    "barbell", "ez_bar", "dumbbell", "kettlebell", "machine", "cable", "smith",
    "bodyweight", "band", "trap_bar", "cardio", "other",
]  # fmt: skip


class CreateExerciseRequest(RequestDTO):
    """New exercise."""

    name: Name
    mode: LoadMode
    count_mode: CountMode = CountMode.SIMULTANEOUS
    muscle_group: MuscleGroup = "other"
    equipment_key: Equipment = "other"
    aliases: Aliases = Field(default_factory=list)
    step_g: Annotated[_Step, Field(validation_alias=_STEP_ALIAS)] = 2500


class EditExerciseRequest(RequestDTO):
    """Editable fields; a different mode or equipment is another exercise."""

    name: Name | None = None
    aliases: Aliases | None = None
    step_g: Annotated[_Step | None, Field(validation_alias=_STEP_ALIAS)] = None
    archived: bool | None = None


@exercises_router.get(
    "", summary="Search exercises", response_model=ResponseDTO[list[ExerciseDTO]]
)
async def list_exercises(
    actor: FromDishka[Actor],
    query: FromDishka[ListExercisesQuery],
    q: str = "",
    archived: bool = False,
) -> ResponseStruct:
    """Search by name and synonyms."""
    return ResponseStruct(
        data=await query(ListExercisesInput(actor.owner_id, q, archived))
    )


@exercises_router.post(
    "",
    summary="Create an exercise",
    status_code=status.HTTP_201_CREATED,
    response_model=ResponseDTO[ExerciseDTO],
)
async def create_exercise(
    body: CreateExerciseRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[CreateExerciseCommand],
) -> ResponseStruct:
    """Create the owner's own exercise."""
    return ResponseStruct(
        data=await command(
            CreateExerciseInput(ctx=key.context(actor), **body.model_dump())
        )
    )


@exercises_router.patch(
    "/{exercise_id}",
    summary="Edit an exercise",
    response_model=ResponseDTO[ExerciseDTO],
    exceptions=[NotFoundError],
)
async def edit_exercise(
    exercise_id: UUID,
    body: EditExerciseRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[EditExerciseCommand],
) -> ResponseStruct:
    """Rename, tune or archive."""
    return ResponseStruct(
        data=await command(
            EditExerciseInput(
                ctx=key.context(actor), exercise_id=exercise_id, **body.model_dump()
            )
        )
    )
