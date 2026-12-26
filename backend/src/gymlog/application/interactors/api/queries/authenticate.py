"""Interactor to resolve a request's login session."""

from dataclasses import dataclass

from personal_core.application.interactor import Query

from gymlog.application.exception import UnauthorizedError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.owner import IAuthSessionRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.services.access import Actor
from gymlog.application.services.access import hash_token


@dataclass
class AuthenticateInput:
    """Raw token from the cookie."""

    token: str


class AuthenticateQuery(Query[AuthenticateInput, Actor]):
    """Turn a session token into the acting owner."""

    def __init__(
        self,
        clock: IClock,
        auth_sessions: IAuthSessionRepository,
        owners: IOwnerRepository,
    ) -> None:
        """Initialize the interactor."""
        self._clock = clock
        self._auth_sessions = auth_sessions
        self._owners = owners

    async def execute(self, input_data: AuthenticateInput) -> Actor:
        """Return the actor or refuse."""
        token_hash = hash_token(input_data.token)
        found = await self._auth_sessions.get_by_hash(token_hash)
        if found is None or not found.is_valid(self._clock.now()):
            raise UnauthorizedError
        owner = await self._owners.get(found.owner_id)
        if owner is None:
            raise UnauthorizedError
        return Actor(found.owner_id, found.csrf_token, token_hash, owner.timezone)
