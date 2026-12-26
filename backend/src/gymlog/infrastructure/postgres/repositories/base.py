"""Base for repositories that read and write in the command session."""

from typing import TYPE_CHECKING
from typing import cast

from personal_core.application.session import ICommandSession

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class SessionRepository:
    """Holds the request's database session."""

    def __init__(self, session: ICommandSession) -> None:
        """Bind the repository to the unit of work."""
        self._session = cast("AsyncSession", session)
