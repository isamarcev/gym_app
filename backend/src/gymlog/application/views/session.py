"""Training session views."""

from typing import Any

from gymlog.application.views.program import planned_set_view
from gymlog.domain.entities.session import SessionItem
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.stats import plan_fact
from gymlog.domain.stats import session_totals
from gymlog.domain.template import PlannedSet
from gymlog.domain.units import g_to_kg


def result_view(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Result with the weight as a kilogram string."""
    if raw is None:
        return None
    return {
        "load_kg": g_to_kg(raw.get("load_g")),
        "load_unknown": bool(raw.get("load_unknown")),
        "reps": raw.get("reps"),
        "seconds": raw.get("seconds"),
        "rir": raw.get("rir"),
        "load_source": raw.get("load_source"),
        "reps_source": raw.get("reps_source"),
    }


def _item_view(
    item: SessionItem, planned: dict[str, PlannedSet], plan_items: dict[str, Any]
) -> dict[str, Any]:
    previous = item.previous
    return {
        "id": str(item.id),
        "variant_id": str(item.variant_id),
        "name": item.exercise["name"],
        "mode": item.exercise["mode"],
        "count_mode": item.exercise["count_mode"],
        "equipment_key": item.exercise["equipment_key"],
        "step_kg": g_to_kg(item.exercise["step_g"]),
        "position": item.position,
        "rest_s": item.rest_s,
        "note": item.note,
        "plan_note": plan_items.get(item.template_item_key or "", {}).get("note"),
        "alternatives": plan_items.get(item.template_item_key or "", {}).get(
            "alternatives", []
        ),
        "template_item_key": item.template_item_key,
        "replaces_item_id": str(item.replaces_item_id)
        if item.replaces_item_id
        else None,
        "previous": {
            "session_id": previous["session_id"],
            "date": previous["date"],
            "sets": [
                {"kind": row["kind"], **(result_view(row) or {})}
                for row in previous["sets"]
            ],
        }
        if previous
        else None,
        "sets": [
            {
                "id": str(row.id),
                "position": row.position,
                "kind": row.kind.value,
                "status": row.status.value,
                "planned": planned_set_view(planned[row.planned_set_key])
                if row.planned_set_key in planned
                else None,
                "draft": result_view(row.draft),
                "actual": result_view(row.actual),
                "confirmed_at": row.confirmed_at.isoformat()
                if row.confirmed_at
                else None,
            }
            for row in item.ordered_sets()
        ],
    }


def session_header(session: TrainingSession) -> dict[str, Any]:
    """Session without cards."""
    fact = plan_fact(session)
    totals = session_totals(session)
    ended = session.ended_at
    return {
        "id": str(session.id),
        "version": session.version,
        "status": session.status.value,
        "source": session.source.value,
        "name": session.name,
        "program_id": str(session.program_id) if session.program_id else None,
        "program_name": session.plan_snapshot.get("program_name"),
        "revision_no": session.plan_snapshot.get("revision_no"),
        "day_key": session.day_key,
        "local_date": session.local_date.isoformat(),
        "started_at": session.started_at.isoformat(),
        "ended_at": ended.isoformat() if ended else None,
        "duration_s": int((ended - session.started_at).total_seconds())
        # An imported workout may have no duration: then it "ends" at its start.
        if ended and ended > session.started_at
        else None,
        "note": session.note,
        "wellbeing": session.wellbeing,
        "knee_note": session.knee_note,
        "exercise_names": [i.exercise["name"] for i in session.ordered_items()],
        "summary": {
            "work_sets": totals.work_sets,
            "cardio_seconds": totals.cardio_seconds,
            "planned_sets": fact.planned,
            "planned_done": fact.done,
            "in_range": fact.in_range,
            "extra_sets": fact.extra,
            "substituted_sets": fact.substituted,
        },
    }


def session_view(session: TrainingSession) -> dict[str, Any]:
    """Session with cards, rows, plan and facts."""
    planned = session.planned_sets()
    plan_items = {i["key"]: i for i in session.plan_snapshot.get("items", [])}
    return {
        **session_header(session),
        "items": [
            _item_view(item, planned, plan_items) for item in session.ordered_items()
        ],
    }
