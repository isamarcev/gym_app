"""Lookup of the previous comparable workout."""

from datetime import datetime
from typing import Any
from uuid import UUID

from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.domain.enums.training import SetStatus


class PreviousResults:
    """Finds the last finished session with the same exercise variant."""

    def __init__(self, sessions: ISessionRepository) -> None:
        """Initialize the service."""
        self._sessions = sessions

    async def find(
        self, owner_id: UUID, variant_id: UUID, before: datetime
    ) -> dict[str, Any] | None:
        """Return the date and confirmed rows, or None on the first time."""
        session = await self._sessions.previous_with(owner_id, variant_id, before)
        if session is None:
            return None
        rows = [
            {"kind": row.kind.value, **(row.actual or {})}
            for item in session.ordered_items()
            if item.variant_id == variant_id
            for row in item.ordered_sets()
            if row.status is SetStatus.DONE
        ]
        return {
            "session_id": str(session.id),
            "date": session.local_date.isoformat(),
            "sets": rows,
        }
