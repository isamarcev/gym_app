"""Application exceptions."""

from dataclasses import dataclass
from typing import Any

from personal_core.exceptions.core import AppException


@dataclass
class UnauthorizedError(AppException):
    """No valid login."""

    status: int = 401
    code: str = "auth.unauthorized"
    message: str = "Відкрийте застосунок через бота в Telegram"


@dataclass
class ForbiddenError(AppException):
    """Logged in or signed correctly, but not allowed."""

    status: int = 403
    code: str = "auth.forbidden"
    message: str = "Немає доступу"


@dataclass
class TooManyAttemptsError(AppException):
    """Login rate limit."""

    status: int = 429
    code: str = "auth.too_many_attempts"
    message: str = "Забагато спроб входу. Зачекайте хвилину"


@dataclass
class NotFoundError(AppException):
    """Missing, or owned by somebody else (never disclosed which)."""

    status: int = 404
    code: str = "resource.not_found"
    message: str = "Не знайдено"


@dataclass
class ConflictError(AppException):
    """The operation contradicts the current state."""

    status: int = 409
    code: str = "state.conflict"
    message: str = "Дія суперечить поточному стану"
    details: Any | None = None


@dataclass
class VersionConflictError(AppException):
    """Somebody changed the aggregate since the client read it."""

    status: int = 412
    code: str = "version.conflict"
    message: str = "Дані змінилися в іншому вікні"
    details: Any | None = None


@dataclass
class RequestInvalidError(AppException):
    """The request is well-formed but wrong."""

    status: int = 422
    code: str = "request.invalid"
    message: str = "Перевірте дані"
