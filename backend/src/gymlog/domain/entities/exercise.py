"""Exercise variant."""

from dataclasses import dataclass
from dataclasses import field
from typing import Any
from uuid import UUID

from personal_core.domain.entity import UUIDAuditEntity

from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode


@dataclass(eq=False)
class Exercise(UUIDAuditEntity):
    """An exercise on specific equipment with a fixed way to count the load.

    Changing the equipment, mode or count mode makes another variant: results
    of different variants are never compared.
    """

    owner_id: UUID
    name: str
    mode: LoadMode
    count_mode: CountMode = CountMode.SIMULTANEOUS
    muscle_group: str = "other"
    equipment_key: str = "other"
    aliases: list[str] = field(default_factory=list)
    step_g: int = 2500
    catalog_key: str | None = None
    archived: bool = False

    def snapshot(self) -> dict[str, Any]:
        """Fields frozen into a session."""
        return {
            "name": self.name,
            "mode": self.mode.value,
            "count_mode": self.count_mode.value,
            "equipment_key": self.equipment_key,
            "step_g": self.step_g,
        }
