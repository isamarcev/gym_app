"""Reading spreadsheet cells."""

from datetime import datetime

import pytest

from gymlog.domain.importing import Sheet
from gymlog.domain.importing import cell_name
from gymlog.domain.importing import parse_book
from gymlog.domain.importing import parse_date
from gymlog.domain.importing import parse_sets


def pairs(raw: str) -> list[tuple[int | None, int | None]]:
    return [(s.load_g, s.reps) for s in parse_sets(raw).sets]


def test_plain_cell():
    cell = parse_sets("65×12 · 65×10 · 62,5x8")
    assert [(s.load_g, s.reps) for s in cell.sets] == [
        (65_000, 12), (65_000, 10), (62_500, 8),
    ]
    assert cell.issues == []


def test_inherited_weight_needs_a_confirmation():
    cell = parse_sets("50х10, 55х8, 8, 8")
    assert pairs("50х10, 55х8, 8, 8") == [
        (50_000, 10), (55_000, 8), (55_000, 8), (55_000, 8),
    ]
    assert cell.issues == ["inherited_load"]


def test_time_and_bodyweight():
    assert [s.seconds for s in parse_sets("2×60 с").sets] == [60, 60]
    assert [s.seconds for s in parse_sets("10 хв").sets] == [600]
    assert parse_sets("15, 15").issues == []


@pytest.mark.parametrize("raw", ["болить коліно", "65×12?", "65×0", "50х10,55х8"])
def test_unreadable_is_reported_not_guessed(raw):
    cell = parse_sets(raw)
    assert (cell.sets, cell.issues) == ([], ["unparsed"])


def test_dates_without_a_year_stay_without_it():
    assert parse_date("20.12") == (20, 12, None)
    assert parse_date("Пн 20.12.26") == (20, 12, 2026)
    assert parse_date(datetime(2026, 12, 20)) == (20, 12, 2026)
    assert parse_date("31.02") is None


def test_book_with_training_and_measurements():
    training = Sheet(
        "Тиждень 1",
        [
            ["Вправа", "План", "Відпочинок", "20.12", "план 27.12"],
            ["Жим лёжа", "3×12", "90 с", "65×12 · 65×10", "70×12"],
            ["Планка", "2×60", None, "2×60 с", None],
        ],
    )
    body = Sheet(
        "Замеры",
        [
            ["Дата", "Вес", "Талия", "Живот"],
            [datetime(2026, 12, 20), 80.0, "84,5", 90],
        ],
    )
    book = parse_book([training, body])
    assert [(r.exercise_name, r.cell, r.year) for r in book.rows] == [
        ("Жим лёжа", "D2", None), ("Планка", "D3", None),
    ]
    assert [(m.metric_key, m.value_int) for m in book.measurements] == [
        ("body_mass", 80_000), ("waist", 845), ("belly", 900),
    ]
    assert len({r.fingerprint for r in book.rows}) == 2


def test_cell_names():
    assert [cell_name(0, 0), cell_name(1, 26), cell_name(9, 27)] == ["A1", "AA2", "AB10"]


JOURNAL = Sheet(
    "Силові підходи",
    [
        ["Деталі кожного підходу"],
        ["Дата", "ID заняття", "Комплекс", "Вправа", "Підхід №", "Вага, кг", "Повтори",
         "Час, сек", "Тип ваги", "Тип підходу", "Примітки", "RIR"],
        [datetime(2026, 12, 24), "24-B", "B", "Розгинання ніг", 1.0, 40.0, 12.0],
        [datetime(2026, 12, 24), "24-B", "B", "Згинання ніг", 1.0, 35.0, 12.0],
        [datetime(2026, 12, 24), "24-B", "B", "Розгинання ніг", 2.0, 40.0, 12.0,
         None, None, None, "Суперсет", 0.0],
        [datetime(2026, 12, 24), "24-B", "B", "Жим ногами", 1.0, 20.0, 12.0, None,
         "Тренажер", "Розминка"],
        [datetime(2026, 12, 24), "24-B", "B", "Планка", 1.0, None, None, 60.0],
        [datetime(2026, 12, 24), "24-B", "B", "Гіперекстензія", 1.0, None, 15.0],
        [datetime(2026, 12, 24), "24-B", "B", "Жим лежачи", None, 60.0],
    ],
)


def test_journal_with_one_row_per_set():
    workouts = Sheet(
        "Тренування",
        [
            ["Дата", "ID заняття", "Комплекс", "Статус", "Тривалість, хв", "Кардіо, хв",
             "Самопочуття / коліно", "Примітки"],
            [datetime(2026, 12, 24), "24-B", "B", "Виконано", 60.0, 14.0, "Без болю"],
            [None, "C-DEC", "C", "Виконано"],
            [datetime(2026, 12, 28), "28-A", "A", "План", None, 10.0],
        ],
    )
    book = parse_book([JOURNAL, workouts])
    cards = {r.exercise_name: r for r in book.rows}
    assert cards["Розгинання ніг"].raw == "40×12 · 40×12", "a superset is two cards"
    assert cards["Розгинання ніг"].sets[1]["rir"] == 0
    assert cards["Розгинання ніг"].note == "Суперсет"
    assert cards["Жим ногами"].sets[0]["warmup"] is True
    assert cards["Планка"].sets[0]["seconds"] == 60
    assert cards["Гіперекстензія"].sets[0]["load_g"] is None
    assert cards["Кардіо"].sets[0]["seconds"] == 14 * 60
    session = book.sessions[0]
    assert (session.name, session.duration_s, session.note) == ("B", 3600, "Без болю")
    assert [(s["raw"], s["reason"]) for s in book.skipped] == [
        ("24.12.2026 · Жим лежачи", "incomplete"),
        ("C-DEC", "no_date"),
    ]


def test_summaries_and_meals_are_not_measurements():
    summary = Sheet(
        "Огляд", [["Тиждень", "Сер. вага, кг", "Δ ваги, кг"], [datetime(2026, 12, 21), 0, 0]]
    )
    meals = Sheet("Харчування", [["Дата", "Страва", "Маса, г"], [datetime(2026, 12, 15), "Булгур", 120]])
    body = Sheet(
        "Вимірювання",
        [["Дата", "Вага, кг", "Ліва рука, см", "Кроки"], [None, 80.0],
         [datetime(2026, 12, 26), 79.4, 35, 9000]],
    )
    book = parse_book([JOURNAL, summary, meals, body])
    assert [(m.metric_key, m.value_int) for m in book.measurements] == [
        ("body_mass", 79_400), ("custom:Ліва рука", 350),
    ]
    assert ("80", "no_date") in [(s["raw"], s["reason"]) for s in book.skipped]


def test_journal_fingerprint_survives_moved_rows():
    header, *rows = JOURNAL.grid[1:]
    moved = Sheet(JOURNAL.name, [[], [], [], header, *rows])
    keys = [{r.fingerprint for r in parse_book([s]).rows} for s in (JOURNAL, moved)]
    assert keys[0] == keys[1]
