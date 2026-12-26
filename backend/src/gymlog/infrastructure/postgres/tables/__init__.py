"""Sqlalchemy tables."""

from gymlog.infrastructure.postgres.tables.training import map_training_tables


def map_alchemy_tables() -> None:
    """Map all tables."""
    map_training_tables()


__all__ = [
    "map_alchemy_tables",
]
