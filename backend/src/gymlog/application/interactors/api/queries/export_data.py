"""Interactor to export the whole diary."""

import csv
import io
import json
import zipfile
from collections.abc import Mapping
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IAuditRepository
from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.views.exercise import exercise_view
from gymlog.application.views.program import slot_view
from gymlog.application.views.session import session_view

EXPORT_SCHEMA = 1
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class ExportDataQuery(Query[UUID, dict[str, Any]]):
    """Everything the owner entered, without secrets."""

    def __init__(
        self,
        clock: IClock,
        owners: IOwnerRepository,
        exercises: IExerciseRepository,
        programs: IProgramRepository,
        slots: ISlotRepository,
        sessions: ISessionRepository,
        measurements: IMeasurementRepository,
        audit: IAuditRepository,
    ) -> None:
        """Initialize the interactor."""
        self._clock = clock
        self._owners = owners
        self._exercises = exercises
        self._programs = programs
        self._slots = slots
        self._sessions = sessions
        self._measurements = measurements
        self._audit = audit

    async def execute(self, input_data: UUID) -> dict[str, Any]:
        """Return a versioned document."""
        owner = await self._owners.get(input_data)
        if owner is None:
            raise NotFoundError
        revisions = await self._programs.revisions(input_data)
        return {
            "schema": EXPORT_SCHEMA,
            "exported_at": _iso(self._clock.now()),
            "owner": {"timezone": owner.timezone, "settings": owner.settings},
            "exercises": [
                exercise_view(e) for e in await self._exercises.list_all(input_data)
            ],
            "programs": [
                {
                    "id": str(p.id),
                    "name": p.name,
                    "state": p.state.value,
                    "current_round": p.current_round,
                    "revisions": [
                        {
                            "number": r.number,
                            "name": r.name,
                            "goal": r.goal,
                            "rounds_target": r.rounds_target,
                            "weekly_target": r.weekly_target,
                            "template": r.template,
                        }
                        for r in revisions
                        if r.program_id == p.id
                    ],
                }
                for p in await self._programs.list_all(input_data)
            ],
            "slots": [
                {
                    "program_id": str(s.program_id),
                    "round_no": s.round_no,
                    **slot_view(s),
                }
                for s in await self._slots.list_all(input_data)
            ],
            "sessions": [
                session_view(s) | {"plan_snapshot": s.plan_snapshot}
                for s in await self._sessions.finished(input_data)
            ],
            "measurements": [
                {
                    "date": m.local_date.isoformat(),
                    "metric_key": m.metric_key,
                    "value_int": m.value_int,
                    "unit": m.unit,
                    "note": m.note,
                }
                for m in await self._measurements.list_between(input_data, None, None)
            ],
            "corrections": [
                {"subject_id": str(a.subject_id), **a.details}
                for a in await self._audit.list_for(input_data)
            ],
        }


def to_json(document: dict[str, Any]) -> bytes:
    """Serialise the export as readable JSON."""
    return json.dumps(document, ensure_ascii=False, indent=2).encode()


def to_csv_zip(document: dict[str, Any]) -> bytes:
    """Flatten the export into one CSV per entity."""
    sets = [
        {
            "session_id": session["id"],
            "date": session["local_date"],
            "session": session["name"],
            "exercise": item["name"],
            "mode": item["mode"],
            "count_mode": item["count_mode"],
            "set_no": row["position"] + 1,
            "kind": row["kind"],
            "status": row["status"],
            "plan_kg": (row["planned"] or {}).get("load_kg"),
            "plan_reps_min": (row["planned"] or {}).get("reps_min"),
            "plan_reps_max": (row["planned"] or {}).get("reps_max"),
            "plan_seconds": (row["planned"] or {}).get("seconds"),
            "kg": (row["actual"] or {}).get("load_kg"),
            "load_unknown": (row["actual"] or {}).get("load_unknown"),
            "reps": (row["actual"] or {}).get("reps"),
            "seconds": (row["actual"] or {}).get("seconds"),
            "rir": (row["actual"] or {}).get("rir"),
        }
        for session in document["sessions"]
        for item in session["items"]
        for row in item["sets"]
    ]
    session_fields = (
        "id", "local_date", "name", "program_name", "started_at", "ended_at",
        "note", "wellbeing", "knee_note",
    )  # fmt: skip
    tables: dict[str, Sequence[Mapping[str, Any]]] = {
        "sets": sets,
        "sessions": [{k: s[k] for k in session_fields} for s in document["sessions"]],
        "exercises": [
            {**e, "aliases": ", ".join(e["aliases"])} for e in document["exercises"]
        ],
        "measurements": document["measurements"],
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, rows in tables.items():
            archive.writestr(f"{name}.csv", _csv(rows))
    return buffer.getvalue()


def _csv(rows: Sequence[Mapping[str, Any]]) -> str:
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: safe_cell(v) for k, v in row.items()} for row in rows)
    # why: Excel needs the BOM to read Cyrillic CSV as UTF-8.
    return "\ufeff" + out.getvalue()


def safe_cell(value: Any) -> Any:
    """Keep spreadsheet apps from running text as a formula."""
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return f"'{value}"
    return value


def _iso(moment: datetime) -> str:
    return moment.isoformat()
