"""Training statistics: pure functions over finished sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from datetime import timedelta
from typing import TYPE_CHECKING

from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Mapping
    from collections.abc import Sequence

    from gymlog.domain.entities.session import SessionItem
    from gymlog.domain.entities.session import SetEntry
    from gymlog.domain.entities.session import TrainingSession
    from gymlog.domain.results import SetResult
    from gymlog.domain.template import PlannedSet

MASS_WINDOW_DAYS = 7

# why: only these totals are comparable. Bare plates hide the bar's weight,
# assistance is a counterweight, bodyweight is unknown (spec 01, "Обʼєм").
VOLUME_MULTIPLIER = {
    LoadMode.BAR_TOTAL: 1,
    LoadMode.MACHINE: 1,
    LoadMode.PAIR_EACH: 2,
}


def volume_multiplier(item: SessionItem) -> int | None:
    """Weight multiplier of the card or None when volume makes no sense."""
    if item.exercise["count_mode"] == CountMode.PER_SIDE:
        return None
    return VOLUME_MULTIPLIER.get(item.mode)


def done_sets(item: SessionItem, kind: SetKind | None = None) -> list[SetEntry]:
    """Confirmed rows of a card."""
    return [
        s
        for s in item.ordered_sets()
        if s.status is SetStatus.DONE and (kind is None or s.kind is kind)
    ]


@dataclass
class Volume:
    """Volume in gram-reps with its coverage."""

    gram_reps: int | None
    counted: int
    total: int


def item_volume(items: Iterable[SessionItem]) -> Volume:
    """Working volume of cards of one variant."""
    gram_reps = counted = total = 0
    applicable = False
    for item in items:
        multiplier = volume_multiplier(item)
        for row in done_sets(item, SetKind.WORK):
            total += 1
            result = row.result
            if multiplier is None or result is None:
                continue
            applicable = True
            if result.load_g is None or result.reps is None:
                continue
            gram_reps += result.load_g * result.reps * multiplier
            counted += 1
    return Volume(gram_reps if applicable and counted else None, counted, total)


@dataclass
class PlanFact:
    """Completion of the original plan; extras are counted apart."""

    planned: int
    done: int
    in_range: int
    extra: int
    substituted: int


def _hit(planned: PlannedSet, result: SetResult) -> bool:
    if planned.seconds is not None:
        return (result.seconds or 0) >= planned.seconds
    if result.reps is None:
        return False
    low = planned.reps_min if planned.reps_min is not None else planned.reps_target
    high = planned.reps_max if planned.reps_max is not None else planned.reps_target
    if low is None and high is None:
        return True
    return (low is None or result.reps >= low) and (high is None or result.reps <= high)


def plan_fact(session: TrainingSession) -> PlanFact:
    """Compare the snapshot with what was confirmed (working rows only)."""
    planned = {
        k: p for k, p in session.planned_sets().items() if p.kind is SetKind.WORK
    }
    out = PlanFact(len(planned), 0, 0, 0, 0)
    for item in session.items:
        for row in done_sets(item, SetKind.WORK):
            goal = planned.get(row.planned_set_key or "")
            if goal is not None:
                out.done += 1
                out.in_range += _hit(goal, row.result) if row.result else 0
            elif item.replaces_item_id is not None:
                out.substituted += 1
            else:
                out.extra += 1
    return out


def best_load(rows: Iterable[SetEntry], mode: LoadMode, min_reps: int) -> int | None:
    """Top working weight at a reps threshold; least help for assistance."""
    loads = [
        r.load_g
        for r in (row.result for row in rows)
        if r and r.load_g is not None and (r.reps or 0) >= min_reps
    ]
    if not loads:
        return None
    return min(loads) if mode is LoadMode.ASSISTANCE else max(loads)


@dataclass
class SessionTotals:
    """Headline numbers of one workout."""

    work_sets: int
    cardio_seconds: int
    timed_seconds: int


def session_totals(session: TrainingSession) -> SessionTotals:
    """Count confirmed work; the warm-up is not work."""
    totals = SessionTotals(0, 0, 0)
    for item in session.items:
        for row in done_sets(item):
            seconds = (row.actual or {}).get("seconds") or 0
            if row.kind is SetKind.CARDIO:
                totals.cardio_seconds += seconds
            elif row.kind is SetKind.WORK:
                totals.work_sets += 1
                totals.timed_seconds += seconds
    return totals


def week_start(day: date) -> date:
    """Monday of the week."""
    return day - timedelta(days=day.weekday())


@dataclass
class WeekSummary:
    """One Monday-to-Sunday week by the local date of the start."""

    start: date
    sessions: int = 0
    work_sets: int = 0
    cardio_seconds: int = 0


def weekly(
    sessions: Sequence[TrainingSession], since: date, until: date
) -> list[WeekSummary]:
    """Weeks of the period, empty ones included."""
    weeks: dict[date, WeekSummary] = {}
    cursor = week_start(since)
    while cursor <= until:
        weeks[cursor] = WeekSummary(cursor)
        cursor += timedelta(days=7)
    for session in sessions:
        week = weeks.get(week_start(session.local_date))
        if week is None:
            continue
        totals = session_totals(session)
        week.sessions += 1
        week.work_sets += totals.work_sets
        week.cardio_seconds += totals.cardio_seconds
    return list(weeks.values())


@dataclass
class MassAverage:
    """Average of the available days in a seven-day window."""

    grams: int
    days: int


def mass_average(values: Mapping[date, int], day: date) -> MassAverage | None:
    """Mean body mass over the last seven calendar days ending on ``day``."""
    window = [
        values[d]
        for d in (day - timedelta(days=n) for n in range(MASS_WINDOW_DAYS))
        if d in values
    ]
    if not window:
        return None
    return MassAverage(round(sum(window) / len(window)), len(window))
