"""App context initialization."""

from dataclasses import dataclass
from logging import Logger

from dishka import AsyncContainer
from personal_core.infrastructure.alchemy import get_alchemy_engine
from personal_core.logging import setup_logging
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker

from gymlog import __version__
from gymlog.infrastructure.postgres.tables import map_alchemy_tables
from gymlog.main.config.ioc import create_container
from gymlog.main.config.settings import Settings


@dataclass
class ProcessContext:
    """Process context."""

    logger: Logger
    settings: Settings
    container: AsyncContainer
    alchemy_engine: AsyncEngine
    version: str = __version__


def setup_context() -> ProcessContext:
    """Initialize app context."""
    # init settings
    settings: Settings = Settings()

    # get sqlalchemy engine
    alchemy_engine: AsyncEngine = get_alchemy_engine(db_settings=settings.postgres)

    # get session maker
    session_maker = async_sessionmaker(
        bind=alchemy_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )

    # map sqlalchemy tables
    map_alchemy_tables()

    # create dependency container
    container: AsyncContainer = create_container(
        context={
            Settings: settings,
            AsyncEngine: alchemy_engine,
            async_sessionmaker[AsyncSession]: session_maker,
        },
    )

    # setup logging
    logger = setup_logging(
        level=settings.logging.LEVEL,
        level_sqlalchemy=settings.logging.LEVEL_SQLALCHEMY,
    )

    return ProcessContext(
        logger=logger,
        settings=settings,
        container=container,
        alchemy_engine=alchemy_engine,
    )
