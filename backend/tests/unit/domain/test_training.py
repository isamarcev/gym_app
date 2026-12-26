"""Domain rules, numbered after docs/spec/04-acceptance.md."""

import uuid
from datetime import UTC
from datetime import date
from datetime import datetime

import pytest

from gymlog.domain.entities.exercise import Exercise
from gymlog.domain.entities.session import TrainingSession
from gymlog.domain.entities.session import build_item
from gymlog.domain.entities.session import new_set_ids
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus
from gymlog.domain.exceptions.training import PlanInvalidError
from gymlog.domain.exceptions.training import ResultInvalidError
from gymlog.domain.exceptions.training import TransitionError
from gymlog.domain.results import SetResult
from gymlog.domain.results import prefill
from gymlog.domain.stats import best_load
from gymlog.domain.stats import done_sets
from gymlog.domain.stats import item_volume
from gymlog.domain.stats import mass_average
from gymlog.domain.stats import plan_fact
from gymlog.domain.stats import session_totals
from gymlog.domain.stats import week_start
from gymlog.domain.template import PlannedSet
from gymlog.domain.units import cm_to_mm
from gymlog.domain.units import g_to_kg
from gymlog.domain.units import kg_to_g

NOW = datetime(2026, 12, 26, 10, tzinfo=UTC)
OWNER = uuid.uuid4()


def exercise(mode: LoadMode, count_mode: CountMode = CountMode.SIMULTANEOUS) -> Exercise:
    return Exercise(
        id=uuid.uuid4(), owner_id=OWNER, name="X", mode=mode, count_mode=count_mode
    )


def reps(kg: str, n: int) -> SetResult:
    return SetResult(load_g=kg_to_g(kg), reps=n)


def session_of(*cards: tuple[Exercise, list[PlannedSet]]) -> TrainingSession:
    session = TrainingSession(
        id=uuid.uuid4(),
        owner_id=OWNER,
        started_at=NOW,
        local_date=NOW.date(),
        timezone="Europe/Kyiv",
        name="A",
        plan_snapshot={
            "items": [{"sets": [p.__dict__ for p in plan]} for _, plan in cards]
        },
    )
    for position, (ex, plan) in enumerate(cards):
        ids = new_set_ids(len(plan))
        rows = [(i, p.kind, p) for i, p in zip(ids, plan, strict=True)]
        session.items.append(build_item(uuid.uuid4(), ex, position, rows, None))
    return session


def work(kg: str | None = None, n: int | None = None) -> PlannedSet:
    return PlannedSet(
        load_g=kg_to_g(kg) if kg else None, reps_min=n, reps_max=n, reps_target=n
    )


def confirm(session: TrainingSession, *results: SetResult) -> None:
    pending = [r for r in session.all_sets() if r.status is SetStatus.PENDING]
    for row, result in zip(pending, results, strict=False):
        session.confirm_set(row.id, result, NOW)


def test_1_and_2_volume_completion_and_range():
    bench = exercise(LoadMode.BAR_TOTAL)
    warmup = PlannedSet(kind=SetKind.WARMUP, load_g=50_000, reps_min=12, reps_max=12)
    session = session_of((bench, [warmup, *(work("65", 12) for _ in range(3))]))
    assert done_sets(session.items[0]) == []
    assert item_volume(session.items).gram_reps is None

    confirm(session, reps("50", 12), reps("65", 12), reps("65", 10), reps("60", 8))

    volume = item_volume(session.items)
    assert (g_to_kg(volume.gram_reps), volume.counted, volume.total) == ("1910", 3, 3)
    fact = plan_fact(session)
    assert (fact.done, fact.planned, fact.in_range) == (3, 3, 1)
    assert [p.load_g for p in session.planned_sets().values()] == [50_000] + [65_000] * 3
    assert session_totals(session).work_sets == 3


def test_3_prefill_from_previous_and_explicit_target():
    previous = [reps("65", 12), reps("65", 10), reps("60", 8)]
    in_range = PlannedSet(reps_min=8, reps_max=12)
    drafts = [prefill(in_range, p, LoadMode.BAR_TOTAL) for p in previous]
    assert [(d["load_g"], d["reps"]) for d in drafts] == [
        (65_000, 12), (65_000, 10), (60_000, 8),
    ]
    target = PlannedSet(reps_min=8, reps_max=12, reps_target=11)
    second = prefill(target, previous[1], LoadMode.BAR_TOTAL)
    assert (second["load_g"], second["reps"]) == (65_000, 11)
    assert (second["load_source"], second["reps_source"]) == ("previous", "plan")
    assert "rir" not in second


def test_3_prefill_edges():
    plan = PlannedSet(reps_min=8, reps_max=12)
    assert prefill(plan, reps("65", 5), LoadMode.BAR_TOTAL)["reps"] == 12
    empty = prefill(plan, None, LoadMode.BAR_TOTAL)
    assert (empty["load_g"], empty["reps"], empty["reps_source"]) == (None, 12, "range_top")
    zero = prefill(PlannedSet(load_g=0, reps_target=5), reps("65", 5), LoadMode.MACHINE)
    assert (zero["load_g"], zero["load_source"]) == (0, "plan")


def test_3_rir_zero_is_not_blank():
    failure = SetResult(load_g=1000, reps=5, rir=0)
    failure.validate(LoadMode.BAR_TOTAL)
    assert SetResult.from_dict(failure.to_dict()).rir == 0
    assert SetResult.from_dict(reps("1", 5).to_dict()).rir is None
    with pytest.raises(ResultInvalidError):
        SetResult(load_g=1000, reps=5, rir=11).validate(LoadMode.BAR_TOTAL)


def test_4_assistance_pair_plates_time():
    pull = exercise(LoadMode.ASSISTANCE)
    session = session_of((pull, [work("45", 10), work("50", 10), work("70", 10)]))
    confirm(session, reps("45", 12), reps("50", 10), reps("70", 10))
    rows = done_sets(session.items[0])
    assert best_load(rows, LoadMode.ASSISTANCE, 10) == 45_000
    assert best_load(rows, LoadMode.ASSISTANCE, 13) is None
    assert item_volume(session.items).gram_reps is None

    pair = session_of((exercise(LoadMode.PAIR_EACH), [work("18", 12)]))
    confirm(pair, reps("18", 12))
    assert g_to_kg(item_volume(pair.items).gram_reps) == "432"

    for ex in (
        exercise(LoadMode.PLATES_ONLY),
        exercise(LoadMode.BAR_TOTAL, CountMode.PER_SIDE),
    ):
        other = session_of((ex, [work("20", 12)]))
        confirm(other, reps("20", 12))
        assert item_volume(other.items).gram_reps is None

    plank = session_of((exercise(LoadMode.TIMED), [PlannedSet(seconds=60)] * 2))
    for row in plank.all_sets():
        plank.confirm_set(row.id, SetResult(seconds=60), NOW)
    assert session_totals(plank).timed_seconds == 120


def test_2_partial_coverage_with_unknown_load():
    session = session_of((exercise(LoadMode.MACHINE), [work("50", 10)] * 3))
    unknown = SetResult(load_unknown=True, reps=10)
    for row, result in zip(
        session.all_sets(), [reps("50", 10), unknown, reps("50", 10)], strict=True
    ):
        row.planned_set_key = None
        session.confirm_set(row.id, result, NOW)
    volume = item_volume(session.items)
    assert (volume.gram_reps, volume.counted, volume.total) == (1_000_000, 2, 3)


def test_5_replace_keeps_done_rows_and_drops_the_weight():
    row_ex, machine = exercise(LoadMode.BAR_TOTAL), exercise(LoadMode.MACHINE)
    session = session_of((row_ex, [work("60", 10) for _ in range(3)]))
    confirm(session, reps("60", 10))
    old = session.items[0]
    new = session.replace_item(old.id, uuid.uuid4(), machine, new_set_ids(2), None)

    assert [s.status for s in old.ordered_sets()] == ["done", "replaced", "replaced"]
    assert [s.draft["load_g"] for s in new.sets] == [None, None]
    assert [s.draft["reps"] for s in new.sets] == [10, 10]
    confirm(session, reps("40", 10), reps("40", 9))
    fact = plan_fact(session)
    assert (fact.done, fact.planned, fact.substituted, fact.extra) == (1, 3, 2, 0)
    assert old.variant_id != new.variant_id


def test_5_finish_needs_a_decision_about_open_rows():
    session = session_of((exercise(LoadMode.MACHINE), [work("50", 10)] * 1))
    with pytest.raises(TransitionError) as empty:
        session.finish(NOW, skip_remaining=True)
    assert empty.value.code == "session.empty"
    session.add_set(session.items[0].id, uuid.uuid4(), SetKind.WORK, SetResult())
    confirm(session, reps("50", 10))
    with pytest.raises(TransitionError) as pending:
        session.finish(NOW, skip_remaining=False)
    assert pending.value.code == "session.has_pending"
    session.finish(NOW, skip_remaining=True)
    assert [r.status for r in session.all_sets()] == ["done", "skipped"]
    with pytest.raises(TransitionError):
        session.undo_set(session.all_sets()[0].id)


def test_undo_keeps_the_input_and_confirm_is_only_from_pending():
    session = session_of((exercise(LoadMode.MACHINE), [work("50", 10)]))
    row = session.all_sets()[0]
    session.confirm_set(row.id, reps("52.5", 9), NOW)
    with pytest.raises(TransitionError):
        session.confirm_set(row.id, reps("52.5", 9), NOW)
    session.undo_set(row.id)
    assert row.actual is None
    assert (row.draft["load_g"], row.draft["reps"]) == (52_500, 9)


@pytest.mark.parametrize(
    ("mode", "result"),
    [
        (LoadMode.BAR_TOTAL, SetResult(reps=10)),
        (LoadMode.BAR_TOTAL, SetResult(load_g=1, reps=0)),
        (LoadMode.BODYWEIGHT, SetResult(load_g=1, reps=5)),
        (LoadMode.TIMED, SetResult(seconds=0)),
        (LoadMode.CARDIO, SetResult(reps=5)),
    ],
)
def test_invalid_results(mode, result):
    with pytest.raises(ResultInvalidError):
        result.validate(mode)


@pytest.mark.parametrize(
    "row",
    [
        PlannedSet(reps_min=12, reps_max=8),
        PlannedSet(reps_min=8, reps_max=12, reps_target=13),
        PlannedSet(seconds=60),
        PlannedSet(kind=SetKind.CARDIO, reps_min=8),
    ],
)
def test_invalid_plan(row):
    with pytest.raises(PlanInvalidError):
        row.validate(LoadMode.BAR_TOTAL)


def test_7_mass_average_and_week_border():
    values = {
        date(2026, 12, 20): 80_000,
        date(2026, 12, 26): 79_400,
        date(2026, 12, 19): 200_000,
    }
    average = mass_average(values, date(2026, 12, 26))
    assert average is not None
    assert (g_to_kg(average.grams), average.days) == ("79.7", 2)
    assert week_start(date(2026, 12, 27)) == date(2026, 12, 21)
    assert week_start(date(2026, 12, 28)) == date(2026, 12, 28)


def test_units_reject_extra_precision_and_floats():
    assert kg_to_g("62,5") == 62_500
    assert g_to_kg(62_500) == "62.5"
    assert g_to_kg(100_000) == "100"
    assert cm_to_mm("92.5") == 925
    for bad in ("1.2345", "-1", "abc", "NaN", 65.0, True, ""):
        with pytest.raises(ValueError):
            kg_to_g(bad)
