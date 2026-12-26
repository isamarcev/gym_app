"""Configuration for DI."""

from dishka import AsyncContainer
from dishka import Provider
from dishka import Scope
from dishka import from_context
from dishka import make_async_container
from dishka import provide
from dishka.integrations.fastapi import FastapiProvider
from personal_core.infrastructure.alchemy_provider import AlchemyProvider

from gymlog.application.ioc import ApplicationProvider
from gymlog.application.services.access import AccessConfig
from gymlog.infrastructure.ioc import InfrastructureProvider
from gymlog.infrastructure.telegram.init_data import InitDataConfig
from gymlog.main.config.settings import AppEnv
from gymlog.main.config.settings import Settings
from gymlog.presentation.auth import AuthProvider
from gymlog.presentation.auth import WebConfig


class SettingsProvider(Provider):
    """Settings provider (DI)."""

    settings = from_context(provides=Settings, scope=Scope.APP)

    @provide(scope=Scope.APP)
    def get_access_config(self, settings: Settings) -> AccessConfig:
        """Provide login rules."""
        return AccessConfig(
            allowed_telegram_id=settings.telegram.ALLOWED_ID,
            timezone=settings.app.TIMEZONE,
        )

    @provide(scope=Scope.APP)
    def get_init_data_config(self, settings: Settings) -> InitDataConfig:
        """Provide the bot secret for signature checks."""
        return InitDataConfig(bot_token=settings.telegram.BOT_TOKEN)

    @provide(scope=Scope.APP)
    def get_web_config(self, settings: Settings) -> WebConfig:
        """Provide cookie and origin rules."""
        dev = settings.app.ENV is AppEnv.DEV
        return WebConfig(
            public_origin=settings.app.PUBLIC_ORIGIN,
            secure_cookie=not dev,
            dev_login=dev and settings.app.DEV_LOGIN,
        )


def create_container(
    context: dict,
) -> AsyncContainer:
    """Create a dependency injection container with all providers.

    Returns:
        A Container instance with all providers
    """
    return make_async_container(
        FastapiProvider(),
        AlchemyProvider(),
        InfrastructureProvider(),
        ApplicationProvider(),
        SettingsProvider(),
        AuthProvider(),
        context=context,
    )
