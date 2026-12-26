"""Program template: an immutable tree of days, items and planned sets."""

from __future__ import annotations

from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING
from typing import Any
from uuid import uuid4

from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SetKind
from gymlog.domain.exceptions.training import PlanInvalidError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from collections.abc import Mapping

    from gymlog.domain.entities.exercise import Exercise

MAX_RIR = 10


def new_key() -> str:
    """Stable key of a day, item or planned set; survives revisions."""
    return uuid4().hex


@dataclass
class PlannedSet:
    """One planned row."""

    kind: SetKind = SetKind.WORK
    load_g: int | None = None
    reps_min: int | None = None
    reps_max: int | None = None
    reps_target: int | None = None
    seconds: int | None = None
    rest_s: int | None = None
    rir_target: int | None = None
    key: str = field(default_factory=new_key)

    def validate(self, mode: LoadMode) -> None:
        """Check the row against the exercise's load mode."""
        if (mode is LoadMode.CARDIO) != (self.kind is SetKind.CARDIO):
            raise PlanInvalidError(message="Тип підходу не відповідає вправі")
        if mode.is_time_based:
            self._validate_time()
        else:
            self._validate_reps()
        if self.load_g is not None and not mode.is_loaded:
            raise PlanInvalidError(message="Для цієї вправи вага не вказується")
        if self.rest_s is not None and self.rest_s < 0:
            raise PlanInvalidError(message="Відпочинок не може бути від’ємним")
        if self.rir_target is not None and not 0 <= self.rir_target <= MAX_RIR:
            raise PlanInvalidError(message="RIR — ціле число від 0 до 10")

    def _validate_time(self) -> None:
        if any(v is not None for v in (self.reps_min, self.reps_max, self.reps_target)):
            raise PlanInvalidError(message="Для вправи на час вкажіть тривалість")
        if self.seconds is not None and self.seconds <= 0:
            raise PlanInvalidError(message="Тривалість має бути більшою за нуль")

    def _validate_reps(self) -> None:
        if self.seconds is not None:
            raise PlanInvalidError(message="Для цієї вправи вкажіть повтори, а не час")
        reps = (self.reps_min, self.reps_max, self.reps_target)
        if any(v is not None and v <= 0 for v in reps):
            raise PlanInvalidError(message="Повтори мають бути більшими за нуль")
        low = self.reps_min if self.reps_min is not None else 1
        if self.reps_max is not None and low > self.reps_max:
            raise PlanInvalidError(message="Мінімум повторів більший за максимум")
        if self.reps_target is not None and (
            self.reps_target < low
            or (self.reps_max is not None and self.reps_target > self.reps_max)
        ):
            raise PlanInvalidError(message="Ціль повторів поза діапазоном")


@dataclass
class TemplateItem:
    """One exercise of a day."""

    variant_id: str
    sets: list[PlannedSet]
    rest_s: int | None = None
    planned_time_s: int | None = None
    note: str | None = None
    alternatives: list[str] = field(default_factory=list)
    key: str = field(default_factory=new_key)


@dataclass
class TemplateDay:
    """One day of the cycle."""

    name: str
    items: list[TemplateItem]
    note: str | None = None
    key: str = field(default_factory=new_key)

    @property
    def set_count(self) -> int:
        """Number of planned rows."""
        return sum(len(item.sets) for item in self.items)

    def estimated_seconds(self) -> int:
        """Rough duration: explicit time when given, else sets plus rest."""
        total = 0
        for item in self.items:
            if item.planned_time_s:
                total += item.planned_time_s
                continue
            for row in item.sets:
                rest = row.rest_s if row.rest_s is not None else item.rest_s
                total += (row.seconds or SECONDS_PER_SET) + (rest or 0)
        return total


SECONDS_PER_SET = 40


@dataclass
class Template:
    """All days of a program revision."""

    days: list[TemplateDay]

    def day(self, key: str) -> TemplateDay | None:
        """Find a day by its stable key."""
        return next((d for d in self.days if d.key == key), None)

    def items(self) -> Iterator[TemplateItem]:
        """Iterate over every item."""
        for day in self.days:
            yield from day.items

    def variant_ids(self) -> set[str]:
        """Exercises referenced by the template, alternatives included."""
        found = {item.variant_id for item in self.items()}
        for item in self.items():
            found.update(item.alternatives)
        return found

    def validate(self, variants: Mapping[str, Exercise]) -> None:
        """Check the whole tree against the owner's exercises."""
        if not self.days:
            raise PlanInvalidError(message="Додайте хоча б один день")
        keys = [d.key for d in self.days] + [i.key for i in self.items()]
        keys += [s.key for i in self.items() for s in i.sets]
        if len(keys) != len(set(keys)):
            raise PlanInvalidError(message="Повторюються внутрішні ключі плану")
        if self.variant_ids() - set(variants):
            raise PlanInvalidError(message="У плані є невідома вправа")
        for day in self.days:
            if not day.name.strip():
                raise PlanInvalidError(message="Дайте назву кожному дню")
            for item in day.items:
                if not item.sets:
                    raise PlanInvalidError(message="У вправі немає жодного підходу")
                for row in item.sets:
                    row.validate(variants[item.variant_id].mode)

    def to_dict(self) -> dict[str, Any]:
        """Serialise for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Template:
        """Restore from JSON storage."""
        return cls(days=[_day_from_dict(day) for day in raw["days"]])


def _day_from_dict(raw: Mapping[str, Any]) -> TemplateDay:
    items = [
        TemplateItem(
            **{
                **item,
                "sets": [
                    PlannedSet(**{**row, "kind": SetKind(row["kind"])})
                    for row in item["sets"]
                ],
            }
        )
        for item in raw["items"]
    ]
    return TemplateDay(**{**raw, "items": items})
