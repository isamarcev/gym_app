"""Interactor to save the measurements of a day."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from personal_core.application.interactor import Command

from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.services.mutation_guard import MutationContext
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.domain.entities.journal import Measurement


@dataclass
class MeasurementValue:
    """One value; None removes the stored one."""

    metric_key: str
    value_int: int | None
    unit: str
    note: str | None = None


@dataclass
class SaveMeasurementsInput:
    """Values of one local date."""

    ctx: MutationContext
    local_date: date
    values: list[MeasurementValue]


class SaveMeasurementsCommand(Command[SaveMeasurementsInput, dict[str, Any]]):
    """Upsert: one value of each metric per day."""

    def __init__(
        self, guard: MutationGuard, measurements: IMeasurementRepository
    ) -> None:
        """Initialize the interactor."""
        self._guard = guard
        self._measurements = measurements

    async def execute(self, input_data: SaveMeasurementsInput) -> dict[str, Any]:
        """Save the values."""
        return await self._guard.run(input_data.ctx, lambda: self._apply(input_data))

    async def _apply(self, data: SaveMeasurementsInput) -> dict[str, Any]:
        owner_id = data.ctx.owner_id
        stored = {
            m.metric_key: m
            for m in await self._measurements.list_between(
                owner_id, data.local_date, data.local_date
            )
        }
        for value in data.values:
            current = stored.get(value.metric_key)
            if value.value_int is None:
                if current is not None:
                    await self._measurements.delete(current)
            elif current is not None:
                current.value_int = value.value_int
                current.note = value.note
            else:
                await self._measurements.add(
                    Measurement(
                        owner_id=owner_id,
                        local_date=data.local_date,
                        metric_key=value.metric_key,
                        value_int=value.value_int,
                        unit=value.unit,
                        note=value.note,
                    )
                )
        return {"date": data.local_date.isoformat(), "saved": len(data.values)}
