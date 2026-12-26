"""Workout routes."""

from datetime import date
from typing import Annotated
from typing import Any
from typing import Literal
from uuid import UUID

from dishka.integrations.fastapi import FromDishka
from fastapi import Query
from fastapi import status
from personal_core.presentation.dto import DTO
from personal_core.presentation.responses import ResponseDTO
from personal_core.presentation.responses import ResponseStruct
from personal_core.presentation.router import AppRouter
from pydantic import Field
from pydantic import RootModel

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.exception import VersionConflictError
from gymlog.application.interactors.api.commands.apply_session_event import (
    ApplySessionEventCommand,
)
from gymlog.application.interactors.api.commands.apply_session_event import (
    ApplySessionEventInput,
)
from gymlog.application.interactors.api.commands.start_session import (
    StartSessionCommand,
)
from gymlog.application.interactors.api.commands.start_session import StartSessionInput
from gymlog.application.interactors.api.queries.get_sessions import GetSessionInput
from gymlog.application.interactors.api.queries.get_sessions import GetSessionQuery
from gymlog.application.interactors.api.queries.get_sessions import ListSessionsInput
from gymlog.application.interactors.api.queries.get_sessions import ListSessionsQuery
from gymlog.application.services import session_events as ev
from gymlog.application.services.access import Actor
from gymlog.domain.enums.training import SetKind
from gymlog.domain.exceptions.training import ResultInvalidError
from gymlog.domain.exceptions.training import TransitionError
from gymlog.presentation.auth import ExpectedVersion
from gymlog.presentation.auth import IdempotencyKey
from gymlog.presentation.controllers.api.v1.fields import Note
from gymlog.presentation.controllers.api.v1.fields import RequestDTO
from gymlog.presentation.controllers.api.v1.fields import ResultRequest
from gymlog.presentation.controllers.api.v1.fields import SessionDTO
from gymlog.presentation.controllers.api.v1.fields import SessionHeaderDTO

sessions_router = AppRouter(tags=["Sessions"], prefix="/sessions")

SetIds = Annotated[list[UUID], Field(min_length=1, max_length=30)]


class StartRequest(RequestDTO):
    """A slot, a repeat of a program day, or an empty body for a free session."""

    slot_id: UUID | None = None
    program_id: UUID | None = None
    day_key: str | None = None


class EditDraftEvent(RequestDTO):
    """Typed values."""

    type: Literal["edit_draft"]
    set_id: UUID
    draft: ResultRequest


class ConfirmSetEvent(RequestDTO):
    """Confirmed values."""

    type: Literal["confirm_set"]
    set_id: UUID
    actual: ResultRequest


class UndoSetEvent(RequestDTO):
    """Back to pending."""

    type: Literal["undo_set"]
    set_id: UUID


class SkipSetEvent(RequestDTO):
    """Closed without a result."""

    type: Literal["skip_set"]
    set_id: UUID


class AddSetEvent(RequestDTO):
    """Extra row."""

    type: Literal["add_set"]
    item_id: UUID
    set_id: UUID
    kind: SetKind = SetKind.WORK
    draft: ResultRequest = Field(default_factory=ResultRequest)


class AddItemEvent(RequestDTO):
    """Extra exercise."""

    type: Literal["add_item"]
    item_id: UUID
    variant_id: UUID
    set_ids: SetIds


class ReplaceItemEvent(RequestDTO):
    """Another exercise for the open rows."""

    type: Literal["replace_item"]
    item_id: UUID
    new_item_id: UUID
    variant_id: UUID
    set_ids: SetIds


class ReorderItemsEvent(RequestDTO):
    """New order of cards."""

    type: Literal["reorder_items"]
    item_ids: Annotated[list[UUID], Field(max_length=60)]


class EditNoteEvent(RequestDTO):
    """Note of a card or of the session."""

    type: Literal["edit_note"]
    item_id: UUID | None = None
    note: Note = None


class FinishEvent(RequestDTO):
    """Close the workout."""

    type: Literal["finish"]
    skip_remaining: bool = False
    note: Note = None
    wellbeing: Annotated[int | None, Field(ge=1, le=5)] = None
    knee_note: Note = None


class CancelEvent(RequestDTO):
    """Drop the workout."""

    type: Literal["cancel"]


class CorrectResultEvent(RequestDTO):
    """Fix a fact after the finish."""

    type: Literal["correct_result"]
    set_id: UUID
    actual: ResultRequest
    reason: Annotated[str, Field(min_length=1, max_length=500)]


class EventRequest(
    RootModel[
        Annotated[
            EditDraftEvent
            | ConfirmSetEvent
            | UndoSetEvent
            | SkipSetEvent
            | AddSetEvent
            | AddItemEvent
            | ReplaceItemEvent
            | ReorderItemsEvent
            | EditNoteEvent
            | FinishEvent
            | CancelEvent
            | CorrectResultEvent,
            Field(discriminator="type"),
        ]
    ]
):
    """One typed event per request."""

    def to_event(self) -> ev.SessionEvent:
        """Convert to the application event."""
        event = self.root
        fields: dict[str, Any] = {
            name: value.to_result() if isinstance(value, ResultRequest) else value
            for name, value in event
            if name != "type"
        }
        return EVENTS[event.type](**fields)


EVENTS: dict[str, type] = {
    "edit_draft": ev.EditDraft,
    "confirm_set": ev.ConfirmSet,
    "undo_set": ev.UndoSet,
    "skip_set": ev.SkipSet,
    "add_set": ev.AddSet,
    "add_item": ev.AddItem,
    "replace_item": ev.ReplaceItem,
    "reorder_items": ev.ReorderItems,
    "edit_note": ev.EditNote,
    "finish": ev.Finish,
    "cancel": ev.Cancel,
    "correct_result": ev.CorrectResult,
}


class HistoryPageDTO(DTO):
    """Page of the history."""

    items: list[SessionHeaderDTO]
    next_cursor: str | None


@sessions_router.post(
    "",
    summary="Start a workout",
    status_code=status.HTTP_201_CREATED,
    response_model=ResponseDTO[SessionDTO],
    exceptions=[NotFoundError, ConflictError],
)
async def start_session(
    body: StartRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[StartSessionCommand],
) -> ResponseStruct:
    """Copy the plan of the day into a new workout."""
    return ResponseStruct(
        data=await command(
            StartSessionInput(
                key.context(actor), body.slot_id, body.program_id, body.day_key
            )
        )
    )


@sessions_router.get("", summary="History", response_model=ResponseDTO[HistoryPageDTO])
async def list_sessions(
    actor: FromDishka[Actor],
    query: FromDishka[ListSessionsQuery],
    since: Annotated[date | None, Query(alias="from")] = None,
    until: Annotated[date | None, Query(alias="to")] = None,
    variant_id: Annotated[UUID | None, Query(alias="variantId")] = None,
    program_id: Annotated[UUID | None, Query(alias="programId")] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ResponseStruct:
    """Return finished workouts, newest first."""
    return ResponseStruct(
        data=await query(
            ListSessionsInput(
                actor.owner_id, since, until, variant_id, program_id, cursor, limit
            )
        )
    )


@sessions_router.get(
    "/{session_id}",
    summary="Workout",
    response_model=ResponseDTO[SessionDTO],
    exceptions=[NotFoundError],
)
async def get_session(
    session_id: UUID, actor: FromDishka[Actor], query: FromDishka[GetSessionQuery]
) -> ResponseStruct:
    """Return the plan snapshot and the facts."""
    return ResponseStruct(data=await query(GetSessionInput(actor.owner_id, session_id)))


@sessions_router.post(
    "/{session_id}/events",
    summary="Change a workout",
    response_model=ResponseDTO[SessionDTO],
    exceptions=[
        NotFoundError,
        TransitionError,
        VersionConflictError,
        ResultInvalidError,
    ],
)
async def session_event(
    session_id: UUID,
    body: EventRequest,
    key: IdempotencyKey,
    version: ExpectedVersion,
    actor: FromDishka[Actor],
    command: FromDishka[ApplySessionEventCommand],
) -> ResponseStruct:
    """Apply one event made against the given version."""
    return ResponseStruct(
        data=await command(
            ApplySessionEventInput(
                key.context(actor), session_id, version, body.to_event()
            )
        )
    )
