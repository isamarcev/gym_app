"""Cookie login, CSRF and request keys (docs/decisions/D-003)."""

import hashlib
import hmac
import time
from collections import defaultdict
from collections import deque
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from dishka import Provider
from dishka import Scope
from dishka import provide
from fastapi import Depends
from fastapi import Header
from fastapi import Request
from fastapi import Response

from gymlog.application.exception import ForbiddenError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.exception import TooManyAttemptsError
from gymlog.application.exception import UnauthorizedError
from gymlog.application.interactors.api.queries.authenticate import AuthenticateInput
from gymlog.application.interactors.api.queries.authenticate import AuthenticateQuery
from gymlog.application.services.access import Actor
from gymlog.application.services.access import IssuedSession
from gymlog.application.services.mutation_guard import MutationContext

COOKIE_NAME = "gymlog_session"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
LOGIN_ATTEMPTS = 10
LOGIN_WINDOW_S = 60.0


@dataclass(frozen=True)
class WebConfig:
    """Cookie and origin rules of this environment."""

    public_origin: str
    secure_cookie: bool
    dev_login: bool


class LoginLimiter:
    """Sliding-window login limit per address; one process, so in memory."""

    def __init__(self) -> None:
        """Start with no attempts."""
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def hit(self, address: str) -> None:
        """Count an attempt or refuse it."""
        now = time.monotonic()
        self._attempts = defaultdict(
            deque,
            {
                k: v
                for k, v in self._attempts.items()
                if v and now - v[-1] <= LOGIN_WINDOW_S
            },
        )
        attempts = self._attempts[address]
        while attempts and now - attempts[0] > LOGIN_WINDOW_S:
            attempts.popleft()
        if len(attempts) >= LOGIN_ATTEMPTS:
            raise TooManyAttemptsError
        attempts.append(now)


def check_origin(request: Request, config: WebConfig) -> None:
    """Accept writes only from the Mini App's own pages."""
    if request.headers.get("origin", "").rstrip("/") != config.public_origin:
        raise ForbiddenError(code="auth.origin", message="Запит з чужого джерела")


class AuthProvider(Provider):
    """Provides the request's Actor from the session cookie."""

    limiter = provide(LoginLimiter, scope=Scope.APP)

    @provide(scope=Scope.REQUEST)
    async def actor(
        self, request: Request, config: WebConfig, authenticate: AuthenticateQuery
    ) -> Actor:
        """Authenticate; writes also need the origin and the CSRF token."""
        token = request.cookies.get(COOKIE_NAME)
        if not token:
            raise UnauthorizedError
        actor = await authenticate(AuthenticateInput(token))
        if request.method not in SAFE_METHODS:
            check_origin(request, config)
            sent = request.headers.get("x-csrf-token", "")
            if not hmac.compare_digest(sent.encode(), actor.csrf_token.encode()):
                raise ForbiddenError(code="auth.csrf", message="Оновіть застосунок")
        return actor


def set_session_cookie(
    response: Response, issued: IssuedSession, config: WebConfig
) -> None:
    """Put the session token into the cookie."""
    response.set_cookie(
        COOKIE_NAME,
        issued.token,
        max_age=issued.max_age,
        secure=config.secure_cookie,
        httponly=True,
        samesite="lax",
        path="/",
    )


@dataclass(frozen=True)
class RequestKey:
    """Idempotency key bound to the exact request."""

    key: UUID
    digest: str

    def context(self, actor: Actor) -> MutationContext:
        """Combine with the actor for the application layer."""
        return MutationContext(actor.owner_id, self.key, self.digest)


async def _request_key(
    request: Request, idempotency_key: Annotated[UUID, Header()]
) -> RequestKey:
    body = await request.body()
    head = f"{request.method} {request.url.path}\n".encode()
    return RequestKey(idempotency_key, hashlib.sha256(head + body).hexdigest())


IdempotencyKey = Annotated[RequestKey, Depends(_request_key)]


def _expected_version(if_match: Annotated[str, Header()]) -> int:
    try:
        return int(if_match.strip().strip('"'))
    except ValueError as exc:
        raise RequestInvalidError(message="Некоректна версія в If-Match") from exc


ExpectedVersion = Annotated[int, Depends(_expected_version)]
