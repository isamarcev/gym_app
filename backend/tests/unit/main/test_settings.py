"""Production refuses to start with a hole."""

import pytest
from pydantic import ValidationError

from gymlog.main.config.settings import Settings

GOOD = {
    "APP_ENV": "production",
    "APP_DEV_LOGIN": "false",
    "APP_DEBUG": "false",
    "APP_PUBLIC_ORIGIN": "https://gym.example.com",
    "TELEGRAM_BOT_TOKEN": "1:x",
    "TELEGRAM_ALLOWED_ID": "42",
}


def build(monkeypatch, **changes: str) -> Settings:
    for name, value in {**GOOD, **changes}.items():
        monkeypatch.setenv(name, value)
    return Settings()


def test_good_configuration(monkeypatch):
    assert build(monkeypatch).telegram.ALLOWED_ID == 42


@pytest.mark.parametrize(
    "changes",
    [
        {"APP_DEV_LOGIN": "true"},
        {"APP_DEBUG": "true"},
        {"TELEGRAM_BOT_TOKEN": ""},
        {"TELEGRAM_ALLOWED_ID": ""},
        {"APP_PUBLIC_ORIGIN": "http://gym.example.com"},
    ],
)
def test_bad_configuration(monkeypatch, changes):
    with pytest.raises(ValidationError):
        build(monkeypatch, **changes)
