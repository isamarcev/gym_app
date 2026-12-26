"""Alembic environment configuration for database migrations.

This module configures Alembic for database migrations with support for:
- Async SQLAlchemy operations
- Secure SSL connections
- Custom column ordering in generated tables
- Environment-based configuration
- Comprehensive logging

Example usage:
    # Run migrations offline
    alembic upgrade head --sql

    # Run migrations online
    alembic upgrade head

Environment Variables:
    DATABASE_URL: Complete PostgreSQL connection string (optional)
    POSTGRES_USER: Database username (required if DATABASE_URL not set)
    POSTGRES_PASSWORD: Database password (required if DATABASE_URL not set)
    POSTGRES_HOST: Database host (default: localhost)
    POSTGRES_PORT: Database port (default: 5432)
    POSTGRES_DB: Database name (required if DATABASE_URL not set)
    POSTGRES_SSL: Enable SSL connections (default: false)
"""

from __future__ import annotations

import asyncio
import logging
import os
import ssl
from typing import Any

import alembic_postgresql_enum  # noqa: F401
from advanced_alchemy.base import orm_registry
from alembic import context
from alembic.autogenerate import rewriter
from alembic.operations import ops
from alembic.runtime.environment import EnvironmentContext
from sqlalchemy import Column, Connection, MetaData, pool
from sqlalchemy.ext.asyncio import AsyncEngine, async_engine_from_config

from gymlog.infrastructure.postgres.tables import map_alchemy_tables

# Configure logging early
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("alembic.env")

# Import all tables to register them with orm_registry
map_alchemy_tables()

# Alembic configuration
config = context.config
writer = rewriter.Rewriter()


class DatabaseConfig:
    """Database configuration management with security best practices."""

    def __init__(self) -> None:
        """Initialize database configuration from environment variables."""
        self.database_url = self._get_database_url()
        self.ssl_config = self._get_ssl_config()

    @staticmethod
    def _get_database_url() -> str:
        """
        Construct database URL from environment variables.

        Returns:
            str: Complete PostgreSQL connection string

        Raises:
            RuntimeError: If required environment variables are missing
        """
        # Use DATABASE_URL if provided (common in production)
        if db_url := os.environ.get("DATABASE_URL"):
            logger.info("Using DATABASE_URL from environment")
            return db_url

        # Build URL from individual components
        user = os.environ.get("POSTGRES_USER")
        password = os.environ.get("POSTGRES_PASSWORD")
        host = os.environ.get("POSTGRES_HOST", "localhost")
        port = os.environ.get("POSTGRES_PORT", "5432")
        database = os.environ.get("POSTGRES_DB")

        # Validate required parameters
        missing_vars = []
        if not user:
            missing_vars.append("POSTGRES_USER")
        if not password:
            missing_vars.append("POSTGRES_PASSWORD")
        if not database:
            missing_vars.append("POSTGRES_DB")

        if missing_vars:
            raise RuntimeError(
                f"Missing required environment variables: {', '.join(missing_vars)}. "
                "Either set DATABASE_URL or all individual POSTGRES_* variables."
            )

        logger.info(f"Connecting to database: {user}@{host}:{port}/{database}")
        return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{database}"

    @staticmethod
    def _get_ssl_config() -> dict[str, Any]:
        """
        Configure SSL settings for database connection.

        Returns:
            dict: SSL configuration for SQLAlchemy connection
        """
        ssl_enabled = os.environ.get("POSTGRES_SSL", "false").lower() in {
            "1", "true", "yes", "on", "enabled"
        }

        if not ssl_enabled:
            logger.info("SSL disabled for database connection")
            return {}

        logger.info("SSL enabled for database connection")
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        return {"ssl": ssl_context}


@writer.rewrites(ops.CreateTableOp)
def order_table_columns(
        context: EnvironmentContext,  # noqa: ARG001
        revision: tuple[str, ...],  # noqa: ARG001
        op: ops.CreateTableOp,
) -> ops.CreateTableOp:
    """
    Reorder table columns for consistent schema generation.

    Orders columns with the following priority:
    1. Primary key (id) - first
    2. Regular columns - middle (original order)
    3. ORM sentinel - near end
    4. Audit columns (created_at, updated_at) - last

    Args:
        context: Alembic environment context
        revision: Migration revision tuple
        op: Create table operation to modify

    Returns:
        ops.CreateTableOp: Modified operation with reordered columns
    """
    # Define column ordering priorities
    column_priorities = {
        "id": -100,  # Primary key first
        "sa_orm_sentinel": 3001,  # ORM sentinel near end
        "created_at": 3002,  # Audit columns last
        "updated_at": 3003,
    }

    # Create list of (priority, column) tuples
    prioritized_columns = []
    for index, column in enumerate(op.columns):
        if isinstance(column, Column):
            priority = column_priorities.get(column.key, index)
        else:
            priority = 2000  # Default priority for non-Column objects

        prioritized_columns.append((priority, column.copy()))

    # Sort by priority and extract columns
    ordered_columns = [
        col for _, col in sorted(prioritized_columns, key=lambda x: x[0])
    ]

    logger.debug(f"Reordered columns for table '{op.table_name}': "
                 f"{[col.key if hasattr(col, 'key') else str(col) for col in ordered_columns]}")

    return ops.CreateTableOp(
        table_name=op.table_name,
        columns=ordered_columns,
        schema=op.schema,
        _namespace_metadata=op._namespace_metadata,  # noqa: SLF001
        **op.kw,
    )


def get_target_metadata() -> MetaData:
    """
    Get the target metadata for migrations.

    Returns:
        MetaData: SQLAlchemy metadata containing all registered tables
    """
    return orm_registry.metadata


def configure_offline_context(database_url: str, target_metadata: MetaData) -> None:
    """
    Configure Alembic context for offline (SQL generation) mode.

    Args:
        database_url: Database connection string
        target_metadata: SQLAlchemy metadata object
    """
    logger.info("Configuring offline migration context")

    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        user_module_prefix="sa.",
        render_as_batch=True,
        process_revision_directives=writer,
    )


def run_migrations_with_connection(connection: Connection, target_metadata: MetaData) -> None:
    """
    Execute migrations using an existing database connection.

    Args:
        connection: Active SQLAlchemy connection
        target_metadata: SQLAlchemy metadata object
    """
    logger.info("Configuring online migration context")

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        user_module_prefix="sa.",
        render_as_batch=True,
        process_revision_directives=writer,
    )

    with context.begin_transaction():
        logger.info("Running migrations...")
        context.run_migrations()
        logger.info("Migrations completed successfully")


def create_async_engine(database_url: str, ssl_config: dict[str, Any]) -> AsyncEngine:
    """
    Create async SQLAlchemy engine with proper configuration.

    Args:
        database_url: Database connection string
        ssl_config: SSL configuration dictionary

    Returns:
        AsyncEngine: Configured async SQLAlchemy engine
    """
    # Get Alembic configuration section
    alembic_config = config.get_section(config.config_ini_section, {})

    # Override URL in configuration
    alembic_config["sqlalchemy.url"] = database_url

    logger.info("Creating async database engine")

    return async_engine_from_config(
        alembic_config,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # No connection pooling for migrations
        future=True,
        echo=False,  # Disable SQL echo in production
        connect_args=ssl_config,
    )


async def run_async_migrations(
        database_url: str,
        ssl_config: dict[str, Any],
        target_metadata: MetaData
) -> None:
    """
    Execute migrations using async SQLAlchemy engine.

    Args:
        database_url: Database connection string
        ssl_config: SSL configuration dictionary
        target_metadata: SQLAlchemy metadata object
    """
    engine = create_async_engine(database_url, ssl_config)

    try:
        async with engine.connect() as connection:
            await connection.run_sync(
                run_migrations_with_connection,
                target_metadata
            )
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        raise
    finally:
        logger.info("Disposing database engine")
        await engine.dispose()


def run_migrations_offline() -> None:
    """Run migrations in offline (SQL generation) mode."""
    try:
        db_config = DatabaseConfig()
        target_metadata = get_target_metadata()

        configure_offline_context(db_config.database_url, target_metadata)

        with context.begin_transaction():
            context.run_migrations()

        logger.info("Offline migrations completed successfully")

    except Exception as e:
        logger.error(f"Offline migration failed: {e}")
        raise


def run_migrations_online() -> None:
    """Run migrations in online (database connection) mode."""
    try:
        db_config = DatabaseConfig()
        target_metadata = get_target_metadata()

        asyncio.run(run_async_migrations(
            db_config.database_url,
            db_config.ssl_config,
            target_metadata
        ))

        logger.info("Online migrations completed successfully")

    except Exception as e:
        logger.error(f"Online migration failed: {e}")
        raise


def main() -> None:
    """Main entry point for Alembic migrations."""
    # Set the database URL in Alembic config
    try:
        db_config = DatabaseConfig()
        config.set_main_option("sqlalchemy.url", db_config.database_url)
    except Exception as e:
        logger.error(f"Failed to configure database: {e}")
        raise

    # Execute migrations based on mode
    if context.is_offline_mode():
        logger.info("Starting offline migrations...")
        run_migrations_offline()
    else:
        logger.info("Starting online migrations...")
        run_migrations_online()


# Execute migrations
if __name__ == "__main__":
    main()
else:
    # Called by Alembic
    main()
