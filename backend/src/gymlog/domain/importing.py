"""Reading the old spreadsheet: text of the cells into candidate facts.

Nothing here guesses silently. Whatever is not literally in the cell (a year,
a repeated weight) is reported as an issue the owner has to accept.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import field
from datetime import date
from datetime import datetime
from decimal import Decimal
from decimal import InvalidOperation
from typing import TYPE_CHECKING
from typing import Any

from gymlog.domain.units import cm_to_mm
from gymlog.domain.units import g_to_kg
from gymlog.domain.units import kg_to_g

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Sequence

Cell = str | int | float | datetime | date | None

ISSUE_NO_YEAR = "no_year"
ISSUE_INHERITED = "inherited_load"
ISSUE_UNPARSED = "unparsed"
ISSUE_UNKNOWN_EXERCISE = "unknown_exercise"

HEADER_SEARCH_ROWS = 15
_DATE = re.compile(r"(?<!\d)(\d{1,2})[./](\d{1,2})(?:[./](\d{2}|\d{4}))?(?!\d)")
_TIMES = "x\u0445\u00d7*"  # latin x, cyrillic ha, multiplication sign, asterisk
_NUM = r"\d+(?:[.,]\d+)?"
_LOADED = re.compile(rf"^({_NUM})\s*(?:кг|kg)?\s*[{_TIMES}]\s*(\d+)$", re.IGNORECASE)
_BARE = re.compile(r"^(\d+)$")
_SETS_SECONDS = re.compile(
    rf"^(?:(\d+)\s*[{_TIMES}]\s*)?(\d+)\s*(?:с|сек|s|sec)\.?$", re.IGNORECASE
)
_MINUTES = re.compile(rf"^({_NUM})\s*(?:хв|мин|min|м)\.?$", re.IGNORECASE)
_SPLIT = re.compile(r"\s*[·;\n]\s*|\s*,\s+|\s+/\s+")
_PLANNED_HEADER = re.compile(r"план|plan", re.IGNORECASE)

# why: order matters, waist and belly are different measurements and "обхват
# талії" must never land in "живіт".
_GIRTHS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("waist", ("тал", "waist")),
    ("belly", ("живіт", "живот", "belly")),
    ("chest", ("груд", "chest")),
    ("hips", ("стегн", "бедр", "бёдр", "hip")),
)
# why exact names: "Маса, г" of a meal and "Сер. вага" of a summary are not the
# owner's weight on that day.
_BODY_MASS = re.compile(
    r"^(?:маса|масса|вага|вес|weight)(?: (?:тіла|тела))?(?:, ?кг|, ?kg)?$",
    re.IGNORECASE,
)
_CENTIMETRES = re.compile(r",? ?(?:см|cm)\.?$", re.IGNORECASE)
_DATE_HEADER = re.compile(r"^(?:дата|date)$", re.IGNORECASE)

# Columns of a journal with one row per set.
_SET_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", r"^(дата|date)$"),
    ("session", r"^id"),
    ("day", r"^(комплекс|день)"),
    ("exercise", r"^(вправа|упражнение|exercise)"),
    ("load", r"^(вага|вес|weight)"),
    ("reps", r"^(повтор|reps)"),
    ("seconds", r"^(час|время|time)"),
    ("kind", r"^тип (підходу|подхода)"),
    ("note", r"^(приміт|примеч|note)"),
    ("rir", r"^rir$"),
)
# Columns of a journal with one row per workout.
_SESSION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", r"^(дата|date)$"),
    ("session", r"^id"),
    ("day", r"^(комплекс|день)"),
    ("status", r"^статус"),
    ("duration", r"^(тривалість|длительность)"),
    ("cardio", r"^кард[іи]о"),
    ("feeling", r"^самопочу"),
    ("note", r"^(приміт|примеч|note)"),
)
_WARMUP = re.compile(r"розмин|размин|warm", re.IGNORECASE)
_DONE = re.compile(r"викон|выполн|done", re.IGNORECASE)
CARDIO_NAME = "Кардіо"


@dataclass
class ParsedSet:
    """A set read from a cell."""

    load_g: int | None = None
    reps: int | None = None
    seconds: int | None = None
    inherited: bool = False
    warmup: bool = False
    rir: int | None = None


@dataclass
class ParsedCell:
    """Sets of a cell and what is doubtful about them."""

    sets: list[ParsedSet] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


@dataclass
class ImportRow:
    """One exercise on one date, with the source it came from."""

    fingerprint: str
    sheet: str
    cell: str
    raw: str
    date_raw: str
    day: int
    month: int
    year: int | None
    exercise_name: str
    sets: list[dict[str, Any]]
    issues: list[str]
    session_key: str = ""
    note: str | None = None


@dataclass
class ImportSession:
    """What a journal says about a whole workout."""

    key: str
    name: str
    duration_s: int | None = None
    note: str | None = None


@dataclass
class ImportMeasurement:
    """One measurement with its source."""

    sheet: str
    cell: str
    raw: str
    date_raw: str
    day: int
    month: int
    year: int | None
    metric_key: str
    unit: str
    value_int: int
    issues: list[str]


@dataclass
class ParsedBook:
    """Everything recognised in a file."""

    rows: list[ImportRow] = field(default_factory=list)
    measurements: list[ImportMeasurement] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    sessions: list[ImportSession] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialise for staging."""
        return asdict(self)


@dataclass
class Sheet:
    """A sheet as a plain grid."""

    name: str
    grid: Sequence[Sequence[Cell]]


def parse_date(value: Cell) -> tuple[int, int, int | None] | None:
    """Day, month and the year only if it is written down."""
    if isinstance(value, datetime | date):
        return value.day, value.month, value.year
    if not isinstance(value, str):
        return None
    match = _DATE.search(value)
    if match is None:
        return None
    day, month = int(match[1]), int(match[2])
    year = int(match[3]) if match[3] else None
    if year is not None and year < 100:  # noqa: PLR2004 -- two-digit year
        year += 2000
    try:
        date(year or 2000, month, day)
    except ValueError:
        return None
    return day, month, year


def parse_sets(raw: str) -> ParsedCell:
    """Read the sets of a cell; tests list the accepted notations."""
    out = ParsedCell()
    last_load: int | None = None
    for part in (p for p in _SPLIT.split(raw.strip()) if p):
        if match := _SETS_SECONDS.match(part):
            out.sets += [ParsedSet(seconds=int(match[2]))] * int(match[1] or 1)
        elif match := _MINUTES.match(part):
            minutes = Decimal(match[1].replace(",", "."))
            out.sets.append(ParsedSet(seconds=int(minutes * 60)))
        elif match := _LOADED.match(part):
            last_load = kg_to_g(match[1])
            out.sets.append(ParsedSet(load_g=last_load, reps=int(match[2])))
        elif match := _BARE.match(part):
            inherited = last_load is not None
            out.sets.append(
                ParsedSet(load_g=last_load, reps=int(match[1]), inherited=inherited)
            )
            if inherited and ISSUE_INHERITED not in out.issues:
                out.issues.append(ISSUE_INHERITED)
        else:
            return ParsedCell(issues=[ISSUE_UNPARSED])
    if any(s.reps == 0 or s.seconds == 0 for s in out.sets):
        return ParsedCell(issues=[ISSUE_UNPARSED])
    return out


def parse_book(sheets: Iterable[Sheet]) -> ParsedBook:
    """Read a workbook in either of the two layouts.

    A journal (one row per set) is the source of truth of its workbook: the
    other sheets are summaries of it, so they are not searched for workouts.
    """
    book = ParsedBook()
    sheets = list(sheets)
    journals = [s for s in sheets if _columns(s, _SET_COLUMNS, _SET_REQUIRED)]
    for sheet in sheets:
        if sheet in journals:
            _read_journal(sheet, book)
        elif _columns(sheet, _SESSION_COLUMNS, _SESSION_REQUIRED):
            _read_sessions(sheet, book)
        elif _measurement_header(sheet) is not None:
            _read_measurements(sheet, book)
        elif not journals:
            _read_training(sheet, book)
    return book


_SET_REQUIRED = frozenset({"date", "exercise", "reps"})
_SESSION_REQUIRED = frozenset({"date", "day", "status"})


def _columns(
    sheet: Sheet, spec: tuple[tuple[str, str], ...], required: frozenset[str]
) -> tuple[int, dict[str, int]] | None:
    """Header row and the position of each known column."""
    for index, row in enumerate(sheet.grid[:HEADER_SEARCH_ROWS]):
        found: dict[str, int] = {}
        for c, value in enumerate(row):
            if not isinstance(value, str):
                continue
            text = value.strip().casefold()
            for key, pattern in spec:
                if key not in found and re.search(pattern, text):
                    found[key] = c
                    break
        if required <= found.keys():
            return index, found
    return None


def _number(value: Cell) -> Decimal | None:
    """Number of a cell; blank and text are both "not stated"."""
    if isinstance(value, bool) or value is None or isinstance(value, datetime | date):
        return None
    try:
        return Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation:
        return None


def _whole(value: Cell) -> int | None:
    number = _number(value)
    if number is None or number != number.to_integral_value():
        return None
    return int(number)


@dataclass
class _Record:
    """Row of a journal by column name."""

    row: Sequence[Cell]
    columns: dict[str, int]

    def get(self, key: str) -> Cell:
        c = self.columns.get(key)
        return self.row[c] if c is not None and c < len(self.row) else None

    def text(self, key: str) -> str:
        return " ".join(_text(self.get(key)).split())


def _session_key(record: _Record) -> str:
    return record.text("session") or f"{record.text('date')}-{record.text('day')}"


def _journal_set(record: _Record) -> ParsedSet | None:
    """A set, or None when the row does not say what was done."""
    reps, seconds = _whole(record.get("reps")), _whole(record.get("seconds"))
    if not reps and not seconds:
        return None
    load = _number(record.get("load"))
    try:
        load_g = None if load is None else kg_to_g(load)
    except ValueError:
        return None
    return ParsedSet(
        load_g=load_g,
        reps=reps if not seconds else None,
        seconds=seconds or None,
        warmup=bool(_WARMUP.search(record.text("kind"))),
        rir=_whole(record.get("rir")),
    )


def _read_journal(sheet: Sheet, book: ParsedBook) -> None:
    header = _columns(sheet, _SET_COLUMNS, _SET_REQUIRED)
    if header is None:
        return
    start, columns = header
    cards: dict[tuple[str, str], ImportRow] = {}
    for r, row in enumerate(sheet.grid[start + 1 :], start + 1):
        record = _Record(row, columns)
        name = record.text("exercise")
        if not name:
            continue
        cell = cell_name(r, columns["exercise"])
        when = parse_date(record.get("date"))
        parsed = _journal_set(record)
        if when is None or parsed is None:
            book.skipped.append(
                {
                    "sheet": sheet.name,
                    "cell": cell,
                    "raw": " · ".join(filter(None, (record.text("date"), name))),
                    "reason": "no_date" if when is None else "incomplete",
                }
            )
            continue
        key = _session_key(record)
        card = cards.get((key, name))
        if card is None:
            card = cards[key, name] = ImportRow(
                fingerprint="",
                sheet=sheet.name,
                cell=cell,
                raw="",
                date_raw=record.text("date"),
                day=when[0],
                month=when[1],
                year=when[2],
                exercise_name=name,
                sets=[],
                issues=[] if when[2] else [ISSUE_NO_YEAR],
                session_key=key,
            )
            book.rows.append(card)
        card.sets.append(asdict(parsed))
        note = record.text("note")
        if note and note not in (card.note or ""):
            card.note = f"{card.note}; {note}" if card.note else note
        if all(s.key != key for s in book.sessions):
            book.sessions.append(ImportSession(key, record.text("day")))
    for card in cards.values():
        card.raw = " · ".join(_set_text(s) for s in card.sets)
        # why not the coordinate: rows move when the journal is edited above.
        card.fingerprint = _digest(
            card.session_key, card.date_raw, card.exercise_name, card.raw
        )


def _set_text(raw: dict[str, Any]) -> str:
    if raw["seconds"]:
        return f"{raw['seconds']} с"
    return f"{g_to_kg(raw['load_g']) or ''}×{raw['reps']}"


def _read_sessions(sheet: Sheet, book: ParsedBook) -> None:
    """Duration, notes and cardio, which have no sets of their own."""
    header = _columns(sheet, _SESSION_COLUMNS, _SESSION_REQUIRED)
    if header is None:
        return
    start, columns = header
    for r, row in enumerate(sheet.grid[start + 1 :], start + 1):
        record = _Record(row, columns)
        if not record.text("day") or not _DONE.search(record.text("status")):
            continue
        when = parse_date(record.get("date"))
        if when is None:
            book.skipped.append(
                {
                    "sheet": sheet.name,
                    "cell": cell_name(r, columns["day"]),
                    "raw": record.text("session") or record.text("day"),
                    "reason": "no_date",
                }
            )
            continue
        key = _session_key(record)
        known = next((s for s in book.sessions if s.key == key), None)
        if known is None:
            known = ImportSession(key, record.text("day"))
            book.sessions.append(known)
        duration = _number(record.get("duration"))
        known.duration_s = int(duration * 60) if duration else None
        known.note = (
            "\n".join(filter(None, (record.text("feeling"), record.text("note"))))
            or None
        )
        cardio = _number(record.get("cardio"))
        if not cardio:
            continue
        seconds = int(cardio * 60)
        book.rows.append(
            ImportRow(
                fingerprint=_digest(
                    key, record.text("date"), CARDIO_NAME, str(seconds)
                ),
                sheet=sheet.name,
                cell=cell_name(r, columns["cardio"]),
                raw=f"{_text(record.get('cardio')).removesuffix('.0')} хв",
                date_raw=record.text("date"),
                day=when[0],
                month=when[1],
                year=when[2],
                exercise_name=CARDIO_NAME,
                sets=[asdict(ParsedSet(seconds=seconds))],
                issues=[] if when[2] else [ISSUE_NO_YEAR],
                session_key=key,
            )
        )


def cell_name(row: int, column: int) -> str:
    """Spreadsheet coordinate of a zero-based cell."""
    letters = ""
    number = column + 1
    while number:
        number, rest = divmod(number - 1, 26)
        letters = chr(65 + rest) + letters
    return f"{letters}{row + 1}"


def _metric(value: Cell) -> tuple[str, str] | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if _BODY_MASS.match(text):
        return "body_mass", "g"
    folded = text.casefold()
    for key, marks in _GIRTHS:
        if any(folded.startswith((m, f"обхват {m}")) for m in marks):
            return key, "mm"
    name = _CENTIMETRES.sub("", text)
    if name != text and name:
        return f"custom:{name}", "mm"
    return None


def _measurement_header(sheet: Sheet) -> tuple[int, dict[int, tuple[str, str]]] | None:
    for index, row in enumerate(sheet.grid[:HEADER_SEARCH_ROWS]):
        if not any(isinstance(v, str) and _DATE_HEADER.match(v.strip()) for v in row):
            continue
        metrics = {c: m for c, v in enumerate(row) if (m := _metric(v))}
        if metrics:
            return index, metrics
    return None


def _read_measurements(sheet: Sheet, book: ParsedBook) -> None:
    header = _measurement_header(sheet)
    if header is None:
        book.skipped.append({"sheet": sheet.name, "reason": "no_header"})
        return
    start, metrics = header
    for r, row in enumerate(sheet.grid[start + 1 :], start + 1):
        when = next((d for v in row if (d := parse_date(v))), None)
        source = next((v for v in row if parse_date(v)), None)
        for c, (key, unit) in metrics.items():
            value = row[c] if c < len(row) else None
            if value is None or value == "":
                continue
            if when is None:
                book.skipped.append(
                    {
                        "sheet": sheet.name,
                        "cell": cell_name(r, c),
                        "raw": _text(value).removesuffix(".0"),
                        "reason": "no_date",
                    }
                )
                continue
            text = re.sub(r"[^\d.,]", "", str(value))
            try:
                parsed = kg_to_g(text) if unit == "g" else cm_to_mm(text)
            except ValueError:
                book.skipped.append(
                    {
                        "sheet": sheet.name,
                        "cell": cell_name(r, c),
                        "raw": str(value),
                        "reason": ISSUE_UNPARSED,
                    }
                )
                continue
            book.measurements.append(
                ImportMeasurement(
                    sheet=sheet.name,
                    cell=cell_name(r, c),
                    raw=str(value),
                    date_raw=_text(source),
                    day=when[0],
                    month=when[1],
                    year=when[2],
                    metric_key=key,
                    unit=unit,
                    value_int=parsed,
                    issues=[] if when[2] else [ISSUE_NO_YEAR],
                )
            )


def _text(value: Cell) -> str:
    if isinstance(value, datetime | date):
        return value.strftime("%d.%m.%Y")
    return "" if value is None else str(value).strip()


def _is_exercise_name(value: Cell) -> bool:
    return (
        isinstance(value, str)
        and bool(re.search(r"[^\W\d_]{3}", value))
        and parse_date(value) is None
    )


def _read_training(sheet: Sheet, book: ParsedBook) -> None:
    columns: dict[int, tuple[Cell, tuple[int, int, int | None]]] = {}
    found_header = False
    for r, row in enumerate(sheet.grid):
        dates = {
            c: (v, d)
            for c, v in enumerate(row)
            if c > 0
            and (d := parse_date(v))
            and not (isinstance(v, str) and _PLANNED_HEADER.search(v))
        }
        if dates and not any(isinstance(v, str) and parse_sets(v).sets for v in row):
            # A sheet may stack several weeks: each header row restarts columns.
            columns, found_header = dates, True
            continue
        name = next((v for v in row if _is_exercise_name(v)), None)
        if not columns or not isinstance(name, str):
            continue
        for c, (header, when) in columns.items():
            value = row[c] if c < len(row) else None
            raw = _text(value)
            if not raw or raw in {"-", "—", "–"}:
                continue
            parsed = parse_sets(raw)
            issues = list(parsed.issues) + ([] if when[2] else [ISSUE_NO_YEAR])
            coordinate = cell_name(r, c)
            book.rows.append(
                ImportRow(
                    fingerprint=_fingerprint(sheet.name, coordinate, name, header, raw),
                    sheet=sheet.name,
                    cell=coordinate,
                    raw=raw,
                    date_raw=_text(header),
                    day=when[0],
                    month=when[1],
                    year=when[2],
                    exercise_name=" ".join(name.split()),
                    sets=[asdict(s) for s in parsed.sets],
                    issues=issues,
                )
            )
    if not found_header:
        book.skipped.append({"sheet": sheet.name, "reason": "no_dates"})


def _fingerprint(sheet: str, cell: str, name: str, header: Cell, raw: str) -> str:
    return _digest(sheet, cell, name, _text(header), raw)


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()
