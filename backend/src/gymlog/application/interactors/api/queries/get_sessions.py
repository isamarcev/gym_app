"""Interactors to read workouts."""

import base64
import binascii
from dataclasses import dataclass
from datetime import date
from datetime import datetime
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.views.session import session_header
from gymlog.application.views.session import session_view


@dataclass
class GetSessionInput:
    """One workout of the owner."""

    owner_id: UUID
    session_id: UUID


class GetSessionQuery(Query[GetSessionInput, dict[str, Any]]):
    """Full workout."""

    def __init__(self, sessions: ISessionRepository) -> None:
        """Initialize the interactor."""
        self._sessions = sessions

    async def execute(self, input_data: GetSessionInput) -> dict[str, Any]:
        """Return the workout; somebody else's one looks missing."""
        session = await self._sessions.get(input_data.owner_id, input_data.session_id)
        if session is None:
            raise NotFoundError
        return session_view(session)


@dataclass
class ListSessionsInput:
    """History filters."""

    owner_id: UUID
    since: date | None = None
    until: date | None = None
    variant_id: UUID | None = None
    program_id: UUID | None = None
    cursor: str | None = None
    limit: int = 30


class ListSessionsQuery(Query[ListSessionsInput, dict[str, Any]]):
    """Finished workouts, newest first."""

    def __init__(self, sessions: ISessionRepository) -> None:
        """Initialize the interactor."""
        self._sessions = sessions

    async def execute(self, input_data: ListSessionsInput) -> dict[str, Any]:
        """Return a page and the cursor of the next one."""
        rows = await self._sessions.page(
            input_data.owner_id,
            input_data.since,
            input_data.until,
            input_data.variant_id,
            input_data.program_id,
            _decode(input_data.cursor) if input_data.cursor else None,
            input_data.limit + 1,
        )
        page = rows[: input_data.limit]
        more = len(rows) > input_data.limit
        return {
            "items": [session_header(s) for s in page],
            "next_cursor": _encode(page[-1].started_at, page[-1].id)
            if more and page
            else None,
        }


def _encode(moment: datetime, row_id: UUID | None) -> str:
    return base64.urlsafe_b64encode(f"{moment.isoformat()}|{row_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, UUID]:
    try:
        moment, row_id = base64.urlsafe_b64decode(cursor).decode().split("|")
        return datetime.fromisoformat(moment), UUID(row_id)
    except (ValueError, binascii.Error) as exc:
        raise RequestInvalidError(message="Некоректний курсор") from exc
