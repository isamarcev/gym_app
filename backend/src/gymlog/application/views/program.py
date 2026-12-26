"""Program views."""

from typing import Any

from gymlog.domain.entities.program import Program
from gymlog.domain.entities.program import ProgramRevision
from gymlog.domain.entities.program import Slot
from gymlog.domain.enums.training import SlotStatus
from gymlog.domain.template import PlannedSet
from gymlog.domain.template import TemplateDay
from gymlog.domain.units import g_to_kg


def planned_set_view(row: PlannedSet) -> dict[str, Any]:
    """JSON-safe planned row."""
    return {
        "key": row.key,
        "kind": row.kind.value,
        "load_kg": g_to_kg(row.load_g),
        "reps_min": row.reps_min,
        "reps_max": row.reps_max,
        "reps_target": row.reps_target,
        "seconds": row.seconds,
        "rest_s": row.rest_s,
        "rir_target": row.rir_target,
    }


def day_view(day: TemplateDay) -> dict[str, Any]:
    """JSON-safe day of a template."""
    return {
        "key": day.key,
        "name": day.name,
        "note": day.note,
        "estimated_seconds": day.estimated_seconds(),
        "items": [
            {
                "key": item.key,
                "variant_id": item.variant_id,
                "rest_s": item.rest_s,
                "planned_time_s": item.planned_time_s,
                "note": item.note,
                "alternatives": item.alternatives,
                "sets": [planned_set_view(row) for row in item.sets],
            }
            for item in day.items
        ],
    }


def program_summary(program: Program, revision: ProgramRevision) -> dict[str, Any]:
    """Program without its content."""
    return {
        "id": str(program.id),
        "name": program.name,
        "state": program.state.value,
        "revision_no": program.revision_no,
        "current_round": program.current_round,
        "goal": revision.goal,
        "starts_on": revision.starts_on.isoformat() if revision.starts_on else None,
        "ends_on": revision.ends_on.isoformat() if revision.ends_on else None,
        "rounds_target": revision.rounds_target,
        "weekly_target": revision.weekly_target,
        "day_names": [day["name"] for day in revision.template["days"]],
    }


def program_view(program: Program, revision: ProgramRevision) -> dict[str, Any]:
    """Program with the full content of its current revision."""
    return {
        **program_summary(program, revision),
        "days": [day_view(day) for day in revision.tree().days],
    }


def slot_view(slot: Slot) -> dict[str, Any]:
    """JSON-safe day of a round."""
    return {
        "id": str(slot.id),
        "day_key": slot.day_key,
        "day_name": slot.day_name,
        "position": slot.position,
        "status": slot.status.value,
        "session_id": str(slot.session_id) if slot.session_id else None,
    }


def next_slot(slots: list[Slot]) -> Slot | None:
    """First day of the round that is still open."""
    return next((s for s in slots if s.status is SlotStatus.PENDING), None)
