"""Exercise view."""

from typing import Any

from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.units import g_to_kg


def exercise_view(exercise: Exercise) -> dict[str, Any]:
    """JSON-safe representation of an exercise."""
    return {
        "id": str(exercise.id),
        **exercise.snapshot(),
        "step_kg": g_to_kg(exercise.step_g),
        "muscle_group": exercise.muscle_group,
        "aliases": exercise.aliases,
        "archived": exercise.archived,
        "is_custom": exercise.catalog_key is None,
    }
