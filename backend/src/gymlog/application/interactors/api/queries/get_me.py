"""Interactor to read the owner's profile."""

from typing import Any

from personal_core.application.interactor import Query

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.services.access import Actor

DEFAULT_SETTINGS: dict[str, Any] = {"timer_enabled": True, "default_rest_s": 90}


class GetMeQuery(Query[Actor, dict[str, Any]]):
    """Profile with settings and the CSRF token of this login."""

    def __init__(self, owners: IOwnerRepository) -> None:
        """Initialize the interactor."""
        self._owners = owners

    async def execute(self, input_data: Actor) -> dict[str, Any]:
        """Return the profile."""
        owner = await self._owners.get(input_data.owner_id)
        if owner is None:
            raise NotFoundError
        return {
            "id": str(owner.id),
            "full_name": owner.full_name,
            "timezone": owner.timezone,
            "settings": {**DEFAULT_SETTINGS, **owner.settings},
            "csrf_token": input_data.csrf_token,
        }
