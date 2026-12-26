"""Telegram init data verification interface."""

from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class TelegramIdentity:
    """User fields taken from verified init data."""

    telegram_id: int
    full_name: str
    digest: str
    signed_at: datetime


class IInitDataVerifier(Protocol):
    """Checks the signature and freshness of Mini App init data."""

    @abstractmethod
    def verify(self, init_data: str, now: datetime) -> TelegramIdentity:
        """Return the identity or raise ``UnauthorizedError``."""
        ...
