"""Program routes."""

from datetime import date
from typing import Annotated
from uuid import UUID

from dishka.integrations.fastapi import FromDishka
from fastapi import Query
from fastapi import status
from personal_core.presentation.responses import ResponseDTO
from personal_core.presentation.responses import ResponseStruct
from personal_core.presentation.router import AppRouter
from pydantic import Field

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.exception import VersionConflictError
from gymlog.application.interactors.api.commands.program_action import ProgramAction
from gymlog.application.interactors.api.commands.program_action import (
    ProgramActionCommand,
)
from gymlog.application.interactors.api.commands.program_action import (
    ProgramActionInput,
)
from gymlog.application.interactors.api.commands.save_program import (
    CreateProgramCommand,
)
from gymlog.application.interactors.api.commands.save_program import CreateProgramInput
from gymlog.application.interactors.api.commands.save_program import ProgramDraft
from gymlog.application.interactors.api.commands.save_program import (
    PublishRevisionCommand,
)
from gymlog.application.interactors.api.commands.save_program import (
    PublishRevisionInput,
)
from gymlog.application.interactors.api.queries.get_programs import GetProgramInput
from gymlog.application.interactors.api.queries.get_programs import GetProgramQuery
from gymlog.application.interactors.api.queries.get_programs import ListProgramsQuery
from gymlog.application.interactors.api.queries.get_today import GetTodayQuery
from gymlog.application.services.access import Actor
from gymlog.application.services.template_resolver import DayDraft
from gymlog.application.services.template_resolver import ItemDraft
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SetKind
from gymlog.domain.exceptions.training import PlanInvalidError
from gymlog.domain.template import PlannedSet
from gymlog.domain.template import new_key
from gymlog.presentation.auth import IdempotencyKey
from gymlog.presentation.controllers.api.v1.fields import LoadKg
from gymlog.presentation.controllers.api.v1.fields import Name
from gymlog.presentation.controllers.api.v1.fields import Note
from gymlog.presentation.controllers.api.v1.fields import ProgramDTO
from gymlog.presentation.controllers.api.v1.fields import ProgramSummaryDTO
from gymlog.presentation.controllers.api.v1.fields import Reps
from gymlog.presentation.controllers.api.v1.fields import RequestDTO
from gymlog.presentation.controllers.api.v1.fields import Rest
from gymlog.presentation.controllers.api.v1.fields import Rir
from gymlog.presentation.controllers.api.v1.fields import Seconds
from gymlog.presentation.controllers.api.v1.fields import TodayDTO

programs_router = AppRouter(tags=["Programs"])

StableKey = Annotated[str | None, Field(min_length=1, max_length=64)]


class PlannedSetRequest(RequestDTO):
    """Planned row."""

    key: StableKey = None
    kind: SetKind = SetKind.WORK
    load_g: LoadKg = None
    reps_min: Reps = None
    reps_max: Reps = None
    reps_target: Reps = None
    seconds: Seconds = None
    rest_s: Rest = None
    rir_target: Rir = None

    def to_planned(self) -> PlannedSet:
        """Convert to the domain value."""
        return PlannedSet(**{**self.model_dump(), "key": self.key or new_key()})


class ItemRequest(RequestDTO):
    """Exercise by id, or by key with a description (example.json)."""

    key: StableKey = None
    variant_id: UUID | None = None
    exercise_key: Annotated[str | None, Field(max_length=80)] = None
    name: Annotated[str | None, Field(max_length=200)] = None
    mode: LoadMode | None = None
    count_mode: CountMode | None = None
    rest_s: Rest = None
    planned_time_s: Seconds = None
    note: Note = None
    alternatives: Annotated[list[UUID], Field(max_length=10)] = Field(
        default_factory=list
    )
    sets: Annotated[list[PlannedSetRequest], Field(min_length=1, max_length=30)]


class DayRequest(RequestDTO):
    """Day of a program."""

    key: StableKey = None
    name: Name
    note: Note = None
    items: Annotated[list[ItemRequest], Field(max_length=30)]


class ProgramRequest(RequestDTO):
    """Full content of a program."""

    name: Name
    goal: Note = None
    starts_on: date | None = None
    ends_on: date | None = None
    rounds_target: Annotated[int | None, Field(ge=1, le=100)] = None
    weekly_target: Annotated[int | None, Field(ge=1, le=14)] = None
    days: Annotated[list[DayRequest], Field(min_length=1, max_length=14)]

    def to_draft(self) -> ProgramDraft:
        """Convert to the application input."""
        return ProgramDraft(
            name=self.name,
            goal=self.goal,
            starts_on=self.starts_on,
            ends_on=self.ends_on,
            rounds_target=self.rounds_target,
            weekly_target=self.weekly_target,
            days=[
                DayDraft(
                    key=day.key,
                    name=day.name,
                    note=day.note,
                    items=[
                        ItemDraft(
                            key=item.key,
                            variant_id=str(item.variant_id)
                            if item.variant_id
                            else None,
                            exercise_key=item.exercise_key,
                            name=item.name,
                            mode=item.mode,
                            count_mode=item.count_mode,
                            rest_s=item.rest_s,
                            planned_time_s=item.planned_time_s,
                            note=item.note,
                            alternatives=[str(a) for a in item.alternatives],
                            sets=[row.to_planned() for row in item.sets],
                        )
                        for item in day.items
                    ],
                )
                for day in self.days
            ],
        )


class RevisionRequest(ProgramRequest):
    """New content based on a known revision."""

    base_revision: int


class ActionRequest(RequestDTO):
    """Lifecycle action."""

    action: ProgramAction
    slot_id: UUID | None = None


@programs_router.get(
    "/today", summary="Today screen", response_model=ResponseDTO[TodayDTO]
)
async def today(
    actor: FromDishka[Actor], query: FromDishka[GetTodayQuery]
) -> ResponseStruct:
    """Return the open session, the next day and the week."""
    return ResponseStruct(data=await query(actor))


@programs_router.get(
    "/programs",
    summary="List programs",
    response_model=ResponseDTO[list[ProgramSummaryDTO]],
)
async def list_programs(
    actor: FromDishka[Actor], query: FromDishka[ListProgramsQuery]
) -> ResponseStruct:
    """Return every program."""
    return ResponseStruct(data=await query(actor.owner_id))


@programs_router.post(
    "/programs",
    summary="Create a draft",
    status_code=status.HTTP_201_CREATED,
    response_model=ResponseDTO[ProgramDTO],
    exceptions=[RequestInvalidError, PlanInvalidError],
)
async def create_program(
    body: ProgramRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[CreateProgramCommand],
) -> ResponseStruct:
    """Create a draft; accepts the body of example.json."""
    return ResponseStruct(
        data=await command(CreateProgramInput(key.context(actor), body.to_draft()))
    )


@programs_router.get(
    "/programs/{program_id}",
    summary="Program with content",
    response_model=ResponseDTO[ProgramDTO],
    exceptions=[NotFoundError],
)
async def get_program(
    program_id: UUID,
    actor: FromDishka[Actor],
    query: FromDishka[GetProgramQuery],
    revision: Annotated[int | None, Query(ge=1)] = None,
) -> ResponseStruct:
    """Return the current or a past revision."""
    return ResponseStruct(
        data=await query(GetProgramInput(actor.owner_id, program_id, revision))
    )


@programs_router.post(
    "/programs/{program_id}/revisions",
    summary="Publish a revision",
    response_model=ResponseDTO[ProgramDTO],
    exceptions=[NotFoundError, VersionConflictError, PlanInvalidError],
)
async def publish_revision(
    program_id: UUID,
    body: RevisionRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[PublishRevisionCommand],
) -> ResponseStruct:
    """Replace the content; the past keeps its own."""
    return ResponseStruct(
        data=await command(
            PublishRevisionInput(
                key.context(actor), program_id, body.base_revision, body.to_draft()
            )
        )
    )


@programs_router.post(
    "/programs/{program_id}/actions",
    summary="Lifecycle and rounds",
    response_model=ResponseDTO[ProgramDTO],
    exceptions=[NotFoundError, ConflictError],
)
async def program_action(
    program_id: UUID,
    body: ActionRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[ProgramActionCommand],
) -> ResponseStruct:
    """Activate, archive, open the next round, skip a day or undo it."""
    return ResponseStruct(
        data=await command(
            ProgramActionInput(
                key.context(actor), program_id, body.action, body.slot_id
            )
        )
    )
