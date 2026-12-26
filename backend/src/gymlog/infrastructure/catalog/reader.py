"""Built-in exercise catalog."""

import json
from functools import cached_property
from pathlib import Path

from gymlog.application.interfaces.catalog import CatalogEntry
from gymlog.application.interfaces.catalog import IExerciseCatalog
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode

CATALOG_PATH = Path(__file__).with_name("exercises.json")


class JsonExerciseCatalog(IExerciseCatalog):
    """Reads the catalog shipped with the package."""

    @cached_property
    def _entries(self) -> list[CatalogEntry]:
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        return [
            CatalogEntry(
                key=row["key"],
                name=row["name"],
                mode=LoadMode(row["mode"]),
                count_mode=CountMode(row.get("count_mode", "simultaneous")),
                muscle_group=row["group"],
                equipment_key=row["equipment"],
                step_g=row["step_g"],
                aliases=row.get("aliases", []),
            )
            for row in raw
        ]

    def entries(self) -> list[CatalogEntry]:
        """Return every built-in exercise."""
        return self._entries
