"""Idempotent writes."""

from collections.abc import Awaitable
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from personal_core.application.session import ICommandSession

from gymlog.application.exception import ConflictError
from gymlog.application.interfaces.repositories.journal import IMutationRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.domain.entities.journal import Mutation


@dataclass(frozen=True)
class MutationContext:
    """Who writes and under which idempotency key."""

    owner_id: UUID
    key: UUID
    request_hash: str


class MutationGuard:
    """Runs a write once per idempotency key, in one transaction.

    The change, the new version and the stored response are committed
    together; a repeat gets the first answer back even if the aggregate has
    moved on since.
    """

    def __init__(
        self,
        session: ICommandSession,
        owners: IOwnerRepository,
        mutations: IMutationRepository,
    ) -> None:
        """Initialize the guard."""
        self._session = session
        self._owners = owners
        self._mutations = mutations

    async def run(
        self, ctx: MutationContext, action: Callable[[], Awaitable[dict[str, Any]]]
    ) -> dict[str, Any]:
        """Execute ``action`` unless this key was already processed."""
        await self._owners.lock(ctx.owner_id)
        known = await self._mutations.find(ctx.owner_id, ctx.key)
        if known is not None:
            if known.request_hash != ctx.request_hash:
                raise ConflictError(
                    code="idempotency.key_reused",
                    message="Цей ключ уже використано для іншого запиту",
                )
            return known.response
        response = await action()
        await self._mutations.add(
            Mutation(
                owner_id=ctx.owner_id,
                key=ctx.key,
                request_hash=ctx.request_hash,
                response=response,
            )
        )
        await self._session.commit()
        return response
