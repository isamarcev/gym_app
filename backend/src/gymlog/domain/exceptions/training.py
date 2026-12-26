"""Domain errors: messages are user-facing and in Ukrainian."""

from dataclasses import dataclass
from typing import Any

from personal_core.exceptions.core import AppException


@dataclass
class PlanInvalidError(AppException):
    """The plan or a result breaks a domain rule."""

    status: int = 422
    code: str = "plan.invalid"
    message: str = "Перевірте план: є некоректні значення"


@dataclass
class ResultInvalidError(AppException):
    """A set result does not fit the exercise's load mode."""

    status: int = 422
    code: str = "result.invalid"
    message: str = "Перевірте вагу та повтори"


@dataclass
class TransitionError(AppException):
    """The requested change is not allowed in the current state."""

    status: int = 409
    code: str = "state.conflict"
    message: str = "Ця дія зараз недоступна"
    details: Any | None = None


@dataclass
class ItemNotFoundError(AppException):
    """A set or an exercise card is missing from the session."""

    status: int = 404
    code: str = "session.item_not_found"
    message: str = "Підхід або вправу не знайдено в цьому тренуванні"
