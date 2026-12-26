"""Spreadsheet reader interface."""

from abc import abstractmethod
from typing import Protocol

from gymlog.domain.importing import Sheet


class ISheetReader(Protocol):
    """Turns an uploaded file into plain grids."""

    @abstractmethod
    def read(self, filename: str, content: bytes) -> list[Sheet]:
        """Read XLSX or CSV; raise ``RequestInvalidError`` for anything else."""
        ...
