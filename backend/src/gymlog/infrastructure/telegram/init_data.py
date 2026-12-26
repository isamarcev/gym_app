"""Mini App init data verification.

See https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from urllib.parse import parse_qsl

from gymlog.application.exception import UnauthorizedError
from gymlog.application.interfaces.init_data import IInitDataVerifier
from gymlog.application.interfaces.init_data import TelegramIdentity


@dataclass(frozen=True)
class InitDataConfig:
    """Bot secret and the freshness window."""

    bot_token: str
    max_age: timedelta = timedelta(minutes=5)
    clock_skew: timedelta = timedelta(seconds=30)


class HmacInitDataVerifier(IInitDataVerifier):
    """Verifies the HMAC signature made with the bot token."""

    def __init__(self, config: InitDataConfig) -> None:
        """Initialize the verifier."""
        self._config = config

    def verify(self, init_data: str, now: datetime) -> TelegramIdentity:
        """Check signature, freshness and the user field, in this order."""
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received = pairs.pop("hash", None)
        if not received or not self._config.bot_token:
            raise UnauthorizedError
        check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
        secret = hmac.new(
            b"WebAppData", self._config.bot_token.encode(), hashlib.sha256
        ).digest()
        expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected.encode(), received.encode()):
            raise UnauthorizedError
        try:
            signed_at = datetime.fromtimestamp(int(pairs["auth_date"]), UTC)
            user = json.loads(pairs["user"])
            telegram_id = int(user["id"])
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise UnauthorizedError from exc
        age = now - signed_at
        if age > self._config.max_age or age < -self._config.clock_skew:
            raise UnauthorizedError(
                code="auth.expired",
                message="Сесія застаріла — закрийте й відкрийте застосунок ще раз",
            )
        names = (user.get("first_name"), user.get("last_name"))
        return TelegramIdentity(
            telegram_id=telegram_id,
            full_name=" ".join(n for n in names if n) or str(telegram_id),
            digest=expected,
            signed_at=signed_at,
        )
