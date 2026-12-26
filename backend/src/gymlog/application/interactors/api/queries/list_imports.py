"""Interactor to list imported files."""

from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.interfaces.repositories.journal import IImportRepository


class ListImportsQuery(Query[UUID, list[dict[str, Any]]]):
    """Imported files with their outcome."""

    def __init__(self, imports: IImportRepository) -> None:
        """Initialize the interactor."""
        self._imports = imports

    async def execute(self, input_data: UUID) -> list[dict[str, Any]]:
        """Return batches without the staged cells."""
        return [
            {
                "id": str(b.id),
                "filename": b.filename,
                "status": b.status,
                "result": b.payload.get("result"),
            }
            for b in await self._imports.list_all(input_data)
        ]
