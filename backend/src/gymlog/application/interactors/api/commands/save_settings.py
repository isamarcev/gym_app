"""Interactor to change the owner's settings."""

from dataclasses import dataclass
from typing import Any

from personal_core.application.interactor import Command

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard


@dataclass
class SaveSettingsInput:
    """Changed settings only."""

    ctx: MutationContext
    changes: dict[str, Any]


class SaveSettingsCommand(Command[SaveSettingsInput, dict[str, Any]]):
    """Merge changed settings into the stored ones."""

    def __init__(self, guard: MutationGuard, owners: IOwnerRepository) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._owners = owners

    async def execute(self, input_data: SaveSettingsInput) -> dict[str, Any]:
        """Save settings and return all of them."""

        async def action() -> dict[str, Any]:
            owner = await self._owners.get(input_data.ctx.owner_id)
            if owner is None:
                raise NotFoundError
            owner.settings = {**owner.settings, **input_data.changes}
            return owner.settings

        return await self._guard.run(input_data.ctx, action)
