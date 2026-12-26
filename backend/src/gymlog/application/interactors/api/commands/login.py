"""Interactors to log in and out."""

from dataclasses import dataclass

from personal_core.application.interactor import Command
from personal_core.application.session import ICommandSession

from gymlog.application.exception import ForbiddenError
from gymlog.application.exception import UnauthorizedError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.init_data import IInitDataVerifier
from gymlog.application.interfaces.repositories.owner import IAuthSessionRepository
from gymlog.application.services.access import AccessConfig
from gymlog.application.services.access import AccessService
from gymlog.application.services.access import Actor
from gymlog.application.services.access import IssuedSession


@dataclass
class TelegramLoginInput:
    """Raw init data exactly as Telegram signed it."""

    init_data: str


class TelegramLoginCommand(Command[TelegramLoginInput, IssuedSession]):
    """Exchange signed init data for a login session, once."""

    def __init__(
        self,
        session: ICommandSession,
        clock: IClock,
        verifier: IInitDataVerifier,
        config: AccessConfig,
        access: AccessService,
        auth_sessions: IAuthSessionRepository,
    ) -> None:
        """Initialize the interactor."""
        self._session = session
        self._clock = clock
        self._verifier = verifier
        self._config = config
        self._access = access
        self._auth_sessions = auth_sessions

    async def execute(self, input_data: TelegramLoginInput) -> IssuedSession:
        """Verify, reject replays and strangers, then issue a session."""
        now = self._clock.now()
        identity = self._verifier.verify(input_data.init_data, now)
        if identity.telegram_id != self._config.allowed_telegram_id:
            raise ForbiddenError
        fresh = await self._auth_sessions.remember_exchange(
            identity.digest, now + self._config.session_ttl
        )
        if not fresh:
            raise UnauthorizedError(
                code="auth.replayed",
                message="Сесія застаріла — закрийте й відкрийте застосунок ще раз",
            )
        issued = await self._access.issue(identity.telegram_id, identity.full_name, now)
        await self._session.commit()
        return issued


@dataclass
class DevLoginInput:
    """Local login without Telegram."""

    telegram_id: int = 1


class DevLoginCommand(Command[DevLoginInput, IssuedSession]):
    """Issue a session for a local test owner; wired only in dev."""

    def __init__(
        self, session: ICommandSession, clock: IClock, access: AccessService
    ) -> None:
        """Initialize the interactor."""
        self._session = session
        self._clock = clock
        self._access = access

    async def execute(self, input_data: DevLoginInput) -> IssuedSession:
        """Log the test owner in."""
        issued = await self._access.issue(
            input_data.telegram_id, "Dev", self._clock.now()
        )
        await self._session.commit()
        return issued


class LogoutCommand(Command[Actor, None]):
    """Revoke the current login session."""

    def __init__(
        self,
        session: ICommandSession,
        clock: IClock,
        auth_sessions: IAuthSessionRepository,
    ) -> None:
        """Initialize the interactor."""
        self._session = session
        self._clock = clock
        self._auth_sessions = auth_sessions

    async def execute(self, input_data: Actor) -> None:
        """Mark the session as revoked."""
        found = await self._auth_sessions.get_by_hash(input_data.token_hash)
        if found is not None:
            found.revoked_at = self._clock.now()
        await self._session.commit()
