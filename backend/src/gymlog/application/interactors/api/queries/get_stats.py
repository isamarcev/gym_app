"""Interactors for progress statistics."""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from personal_core.application.interactor import Query

from gymlog.application.exception import NotFoundError
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.views.exercise import exercise_view
from gymlog.application.views.program import planned_set_view
from gymlog.application.views.session import result_view
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.enums.training import SetKind
from gymlog.domain.stats import best_load
from gymlog.domain.stats import done_sets
from gymlog.domain.stats import item_volume
from gymlog.domain.stats import mass_average
from gymlog.domain.stats import plan_fact
from gymlog.domain.stats import weekly
from gymlog.domain.units import g_to_kg

BODY_MASS = "body_mass"


@dataclass
class PeriodInput:
    """Owner and an inclusive period of local dates."""

    owner_id: UUID
    since: date
    until: date


class WeeklyStatsQuery(Query[PeriodInput, dict[str, Any]]):
    """Regularity by weeks."""

    def __init__(
        self, sessions: ISessionRepository, programs: IProgramRepository
    ) -> None:
        """Initialize the interactor."""
        self._sessions = sessions
        self._programs = programs

    async def execute(self, input_data: PeriodInput) -> dict[str, Any]:
        """Return every week of the period."""
        sessions = await self._sessions.finished(
            input_data.owner_id, input_data.since, input_data.until
        )
        active = await self._programs.get_active(input_data.owner_id)
        target = None
        if active is not None and active.id is not None:
            revision = await self._programs.revision(active.id, active.revision_no)
            target = revision.weekly_target
        return {
            "target": target,
            "weeks": [
                {
                    "start": w.start.isoformat(),
                    "sessions": w.sessions,
                    "work_sets": w.work_sets,
                    "cardio_seconds": w.cardio_seconds,
                }
                for w in weekly(sessions, input_data.since, input_data.until)
            ],
        }


@dataclass
class ExerciseStatsInput:
    """One variant over a period."""

    owner_id: UUID
    variant_id: UUID
    since: date
    until: date
    min_reps: int = 1


class ExerciseStatsQuery(Query[ExerciseStatsInput, dict[str, Any]]):
    """Strength and volume of one exercise variant."""

    def __init__(
        self, sessions: ISessionRepository, exercises: IExerciseRepository
    ) -> None:
        """Initialize the interactor."""
        self._sessions = sessions
        self._exercises = exercises

    async def execute(self, input_data: ExerciseStatsInput) -> dict[str, Any]:
        """Return a point per workout with its coverage."""
        exercise = await self._exercises.get(input_data.owner_id, input_data.variant_id)
        if exercise is None:
            raise NotFoundError
        sessions = await self._sessions.finished(
            input_data.owner_id,
            input_data.since,
            input_data.until,
            variant_id=input_data.variant_id,
        )
        points = []
        for session in sessions:
            items = [
                i
                for i in session.ordered_items()
                if i.variant_id == input_data.variant_id
            ]
            rows = [
                r for i in items for r in done_sets(i) if r.kind is not SetKind.WARMUP
            ]
            if not rows:
                continue
            volume = item_volume(items)
            reps = [r.result.reps or 0 for r in rows if r.result]
            points.append(
                {
                    "session_id": str(session.id),
                    "date": session.local_date.isoformat(),
                    "best_load_kg": g_to_kg(
                        best_load(rows, exercise.mode, input_data.min_reps)
                    ),
                    "best_reps": max(reps, default=0) or None,
                    "total_seconds": sum(
                        (r.result.seconds or 0) for r in rows if r.result
                    )
                    or None,
                    "volume_kg": g_to_kg(volume.gram_reps),
                    "volume_counted": volume.counted,
                    "volume_total": volume.total,
                    "sets": [
                        {"kind": r.kind.value, **(result_view(r.actual) or {})}
                        for r in rows
                    ],
                }
            )
        return {"exercise": exercise_view(exercise), "points": points}


@dataclass
class ComparisonInput:
    """The spreadsheet view: exercises against dates."""

    owner_id: UUID
    since: date
    until: date
    program_id: UUID | None = None
    day_key: str | None = None


class ComparisonQuery(Query[ComparisonInput, dict[str, Any]]):
    """Workouts side by side with the plan each of them had."""

    def __init__(self, sessions: ISessionRepository) -> None:
        """Initialize the interactor."""
        self._sessions = sessions

    async def execute(self, input_data: ComparisonInput) -> dict[str, Any]:
        """Return the columns (dates) and rows (exercise variants)."""
        sessions = await self._sessions.finished(
            input_data.owner_id,
            input_data.since,
            input_data.until,
            program_id=input_data.program_id,
            day_key=input_data.day_key,
        )
        rows: dict[UUID, dict[str, Any]] = {}
        for session in sessions:
            self._add_column(session, rows)
        return {
            "columns": [
                {
                    "session_id": str(s.id),
                    "date": s.local_date.isoformat(),
                    "name": s.name,
                    "revision_no": s.plan_snapshot.get("revision_no"),
                    "planned_sets": (fact := plan_fact(s)).planned,
                    "planned_done": fact.done,
                    "in_range": fact.in_range,
                }
                for s in sessions
            ],
            "rows": list(rows.values()),
        }

    @staticmethod
    def _add_column(session: TrainingSession, rows: dict[UUID, dict[str, Any]]) -> None:
        planned = session.planned_sets()
        plan_items = {i["key"]: i for i in session.plan_snapshot.get("items", [])}
        for item in session.ordered_items():
            row = rows.setdefault(
                item.variant_id,
                {
                    "variant_id": str(item.variant_id),
                    "name": item.exercise["name"],
                    "mode": item.exercise["mode"],
                    "count_mode": item.exercise["count_mode"],
                    "cells": {},
                },
            )
            plan = plan_items.get(item.template_item_key or "")
            cell = row["cells"].setdefault(
                str(session.id),
                {"plan": [], "rest_s": None, "planned_time_s": None, "sets": []},
            )
            if plan is not None:
                cell["plan"] += [
                    planned_set_view(planned[s["key"]]) for s in plan["sets"]
                ]
                cell["rest_s"] = plan["rest_s"]
                cell["planned_time_s"] = plan["planned_time_s"]
            cell["sets"] += [
                {"kind": r.kind.value, **(result_view(r.actual) or {})}
                for r in done_sets(item)
            ]


class ListMeasurementsQuery(Query[PeriodInput, dict[str, Any]]):
    """Body measurements with a seven-day average of the mass."""

    def __init__(self, measurements: IMeasurementRepository) -> None:
        """Initialize the interactor."""
        self._measurements = measurements

    async def execute(self, input_data: PeriodInput) -> dict[str, Any]:
        """Return the values and the average on each day that has one."""
        # why: the window of the first days reaches before the period.
        everything = await self._measurements.list_between(
            input_data.owner_id, None, input_data.until
        )
        mass = {
            m.local_date: m.value_int for m in everything if m.metric_key == BODY_MASS
        }
        averages = []
        for day in sorted(d for d in mass if d >= input_data.since):
            average = mass_average(mass, day)
            if average is not None:
                averages.append(
                    {
                        "date": day.isoformat(),
                        "average_kg": g_to_kg(average.grams),
                        "days": average.days,
                    }
                )
        return {
            "items": [
                {
                    "date": m.local_date.isoformat(),
                    "metric_key": m.metric_key,
                    "value_int": m.value_int,
                    "unit": m.unit,
                    "note": m.note,
                }
                for m in everything
                if m.local_date >= input_data.since
            ],
            "mass_average": averages,
        }
