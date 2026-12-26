"""Base settings for the project."""

from enum import StrEnum

from personal_core.settings import LoggingSettings
from personal_core.settings import PostgresSettings
from pydantic import Field
from pydantic import field_validator
from pydantic import model_validator
from pydantic_settings import BaseSettings
from pydantic_settings import SettingsConfigDict


class AppEnv(StrEnum):
    """Runtime environment."""

    DEV = "dev"
    PRODUCTION = "production"


# noinspection PyPep8Naming
class AppSettings(BaseSettings):
    """Application configuration."""

    model_config = SettingsConfigDict(
        env_file="config/.env",
        env_prefix="APP_",
        extra="ignore",
        env_file_encoding="utf-8",
    )

    """Project name."""
    PROJECT_NAME: str = "Підхід"
    """Project description."""
    PROJECT_DESCRIPTION: str = "Щоденник тренувань: Telegram Mini App"
    """Project slug."""
    PROJECT_SLUG: str = "gymlog"
    """Safe by default: anything unspecified is production."""
    ENV: AppEnv = AppEnv.PRODUCTION
    """Debug mode."""
    DEBUG: bool = False
    """Root Path."""
    ROOT_PATH: str = ""
    """Public origin of the Mini App, checked on every write."""
    PUBLIC_ORIGIN: str = "http://localhost:3000"
    """Login without Telegram; dev on loopback only."""
    DEV_LOGIN: bool = False
    """IANA time zone of a new diary."""
    TIMEZONE: str = "Europe/Kyiv"

    @field_validator("PUBLIC_ORIGIN")
    @classmethod
    def _no_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")


# noinspection PyPep8Naming
class TelegramSettings(BaseSettings):
    """Bot secret and the only person allowed in."""

    model_config = SettingsConfigDict(
        env_file="config/.env",
        env_prefix="TELEGRAM_",
        extra="ignore",
        env_file_encoding="utf-8",
    )

    BOT_TOKEN: str = ""
    ALLOWED_ID: int | None = None

    @field_validator("ALLOWED_ID", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


class Settings(BaseSettings):
    """Settings for the project."""

    app: AppSettings = Field(default_factory=AppSettings)
    telegram: TelegramSettings = Field(default_factory=TelegramSettings)
    postgres: PostgresSettings = Field(default_factory=PostgresSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)

    @model_validator(mode="after")
    def _production_is_locked_down(self) -> "Settings":
        """Refuse to start a production process with a hole or without a key."""
        if self.app.ENV is not AppEnv.PRODUCTION:
            return self
        if self.app.DEV_LOGIN or self.app.DEBUG:
            msg = "APP_DEV_LOGIN and APP_DEBUG are forbidden in production"
            raise ValueError(msg)
        if not self.telegram.BOT_TOKEN or self.telegram.ALLOWED_ID is None:
            msg = "TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_ID are required"
            raise ValueError(msg)
        if not self.app.PUBLIC_ORIGIN.startswith("https://"):
            msg = "APP_PUBLIC_ORIGIN must be an https:// origin"
            raise ValueError(msg)
        return self


# allow only presented classes to be imported from this module
__all__ = ["AppEnv", "AppSettings", "Settings", "TelegramSettings"]
