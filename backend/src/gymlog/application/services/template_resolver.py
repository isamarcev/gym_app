"""Turns a submitted program into a validated template."""

from dataclasses import dataclass
from dataclasses import field
from uuid import UUID
from uuid import uuid4

from gymlog.application.exception import RequestInvalidError
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.template import PlannedSet
from gymlog.domain.template import Template
from gymlog.domain.template import TemplateDay
from gymlog.domain.template import TemplateItem
from gymlog.domain.template import new_key


@dataclass
class ItemDraft:
    """Submitted exercise: by id, or by key with a description (example.json)."""

    sets: list[PlannedSet]
    variant_id: str | None = None
    exercise_key: str | None = None
    name: str | None = None
    mode: LoadMode | None = None
    count_mode: CountMode | None = None
    rest_s: int | None = None
    planned_time_s: int | None = None
    note: str | None = None
    alternatives: list[str] = field(default_factory=list)
    key: str | None = None


@dataclass
class DayDraft:
    """Submitted day."""

    name: str
    items: list[ItemDraft]
    note: str | None = None
    key: str | None = None


class TemplateResolver:
    """Resolves exercises, issues stable keys and validates the plan."""

    def __init__(self, exercises: IExerciseRepository) -> None:
        """Initialize the service."""
        self._exercises = exercises

    async def resolve(self, owner_id: UUID, days: list[DayDraft]) -> Template:
        """Build a template; unknown described exercises are created."""
        known = await self._exercises.list_all(owner_id)
        by_key = {e.catalog_key: e for e in known if e.catalog_key}
        by_id = {str(e.id): e for e in known}
        created: list[Exercise] = []
        tree = []
        for day in days:
            items = []
            for item in day.items:
                exercise = self._exercise_for(item, owner_id, by_key, created)
                if exercise is not None:
                    by_id[str(exercise.id)] = exercise
                items.append(
                    TemplateItem(
                        variant_id=str(exercise.id)
                        if exercise
                        else item.variant_id or "",
                        sets=item.sets,
                        rest_s=item.rest_s,
                        planned_time_s=item.planned_time_s,
                        note=item.note,
                        alternatives=item.alternatives,
                        key=item.key or new_key(),
                    )
                )
            tree.append(
                TemplateDay(
                    name=day.name, items=items, note=day.note, key=day.key or new_key()
                )
            )
        template = Template(days=tree)
        template.validate(by_id)
        await self._exercises.add_many(created)
        return template

    def _exercise_for(
        self,
        item: ItemDraft,
        owner_id: UUID,
        by_key: dict[str, Exercise],
        created: list[Exercise],
    ) -> Exercise | None:
        if item.variant_id is not None:
            return None
        if not item.exercise_key:
            raise RequestInvalidError(message="Оберіть вправу")
        found = by_key.get(item.exercise_key)
        if found is not None:
            if item.mode is not None and item.mode is not found.mode:
                raise RequestInvalidError(
                    code="exercise.mode_mismatch",
                    message=f"«{found.name}»: інший спосіб обліку ваги, ніж у довіднику",
                )
            return found
        if not item.name or item.mode is None:
            raise RequestInvalidError(message=f"Невідома вправа «{item.exercise_key}»")
        exercise = Exercise(
            id=uuid4(),
            owner_id=owner_id,
            name=item.name,
            mode=item.mode,
            count_mode=item.count_mode or CountMode.SIMULTANEOUS,
            catalog_key=item.exercise_key,
        )
        by_key[item.exercise_key] = exercise
        created.append(exercise)
        return exercise
