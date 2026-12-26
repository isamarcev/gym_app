"""Built-in exercise catalog interface."""

from abc import abstractmethod
from dataclasses import dataclass
from dataclasses import field
from typing import Protocol

from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode


@dataclass(frozen=True)
class CatalogEntry:
    """One built-in exercise."""

    key: str
    name: str
    mode: LoadMode
    count_mode: CountMode
    muscle_group: str
    equipment_key: str
    step_g: int
    aliases: list[str] = field(default_factory=list)


class IExerciseCatalog(Protocol):
    """Read access to the built-in catalog."""

    @abstractmethod
    def entries(self) -> list[CatalogEntry]:
        """Return every built-in exercise."""
        ...
