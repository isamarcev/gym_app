"""Statistics, measurements, export and import routes."""

import base64
import binascii
from datetime import date
from datetime import timedelta
from enum import StrEnum
from typing import Annotated
from typing import Any
from uuid import UUID

from dishka.integrations.fastapi import FromDishka
from fastapi import Depends
from fastapi import Query
from fastapi import Response
from fastapi import status
from personal_core.presentation.dto import DTO
from personal_core.presentation.responses import ResponseDTO
from personal_core.presentation.responses import ResponseStruct
from personal_core.presentation.router import AppRouter
from pydantic import Field

from gymlog.application.exception import ConflictError
from gymlog.application.exception import NotFoundError
from gymlog.application.exception import RequestInvalidError
from gymlog.application.interactors.api.commands.import_history import (
    ApplyImportCommand,
)
from gymlog.application.interactors.api.commands.import_history import ApplyImportInput
from gymlog.application.interactors.api.commands.import_history import (
    RevertImportCommand,
)
from gymlog.application.interactors.api.commands.import_history import RevertImportInput
from gymlog.application.interactors.api.commands.import_history import (
    StageImportCommand,
)
from gymlog.application.interactors.api.commands.import_history import StageImportInput
from gymlog.application.interactors.api.commands.save_measurements import (
    MeasurementValue,
)
from gymlog.application.interactors.api.commands.save_measurements import (
    SaveMeasurementsCommand,
)
from gymlog.application.interactors.api.commands.save_measurements import (
    SaveMeasurementsInput,
)
from gymlog.application.interactors.api.queries.export_data import ExportDataQuery
from gymlog.application.interactors.api.queries.export_data import to_csv_zip
from gymlog.application.interactors.api.queries.export_data import to_json
from gymlog.application.interactors.api.queries.get_stats import ComparisonInput
from gymlog.application.interactors.api.queries.get_stats import ComparisonQuery
from gymlog.application.interactors.api.queries.get_stats import ExerciseStatsInput
from gymlog.application.interactors.api.queries.get_stats import ExerciseStatsQuery
from gymlog.application.interactors.api.queries.get_stats import ListMeasurementsQuery
from gymlog.application.interactors.api.queries.get_stats import PeriodInput
from gymlog.application.interactors.api.queries.get_stats import WeeklyStatsQuery
from gymlog.application.interactors.api.queries.list_imports import ListImportsQuery
from gymlog.application.services.access import Actor
from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.units import cm_to_mm
from gymlog.domain.units import g_to_kg
from gymlog.domain.units import kg_to_g
from gymlog.domain.units import mm_to_cm
from gymlog.presentation.auth import IdempotencyKey
from gymlog.presentation.controllers.api.v1.fields import ExerciseDTO
from gymlog.presentation.controllers.api.v1.fields import KindResultDTO
from gymlog.presentation.controllers.api.v1.fields import Note
from gymlog.presentation.controllers.api.v1.fields import PlannedSetDTO
from gymlog.presentation.controllers.api.v1.fields import RequestDTO

progress_router = AppRouter(tags=["Progress"])

MAX_PERIOD = timedelta(days=5 * 366)
MASS = "body_mass"
METRICS_MM = frozenset({"waist", "belly", "chest", "hips"})
CUSTOM_PREFIX = "custom:"


def _period(
    since: Annotated[date, Query(alias="from")],
    until: Annotated[date, Query(alias="to")],
) -> tuple[date, date]:
    if until < since or until - since > MAX_PERIOD:
        raise RequestInvalidError(message="Некоректний період")
    return since, until


Period = Annotated[tuple[date, date], Depends(_period)]


class WeekDTO(DTO):
    """One week."""

    start: date
    sessions: int
    work_sets: int
    cardio_seconds: int


class WeeklyDTO(DTO):
    """Weeks of the period."""

    target: int | None
    weeks: list[WeekDTO]


class PointDTO(DTO):
    """One workout of an exercise."""

    session_id: UUID
    date: date
    best_load_kg: str | None
    best_reps: int | None
    total_seconds: int | None
    volume_kg: str | None
    volume_counted: int
    volume_total: int
    sets: list[KindResultDTO]


class ExerciseStatsDTO(DTO):
    """Progress of an exercise."""

    exercise: ExerciseDTO
    points: list[PointDTO]


class ColumnDTO(DTO):
    """A date of the comparison."""

    session_id: UUID
    date: date
    name: str
    revision_no: int | None
    planned_sets: int
    planned_done: int
    in_range: int


class CellDTO(DTO):
    """Plan and fact of an exercise on a date."""

    plan: list[PlannedSetDTO]
    rest_s: int | None
    planned_time_s: int | None
    sets: list[KindResultDTO]


class RowDTO(DTO):
    """An exercise of the comparison."""

    variant_id: UUID
    name: str
    mode: LoadMode
    count_mode: CountMode
    cells: dict[str, CellDTO]


class ComparisonDTO(DTO):
    """Exercises against dates."""

    columns: list[ColumnDTO]
    rows: list[RowDTO]


class MeasurementDTO(DTO):
    """One stored value in kg or cm."""

    date: date
    metric: str
    value: str
    unit: str
    note: str | None


class MassAverageDTO(DTO):
    """Seven-day average."""

    date: date
    average_kg: str
    days: int


class MeasurementsDTO(DTO):
    """Measurements of the period."""

    items: list[MeasurementDTO]
    mass_average: list[MassAverageDTO]


class MeasurementRequest(RequestDTO):
    """One value; null removes it."""

    metric: Annotated[str, Field(min_length=1, max_length=60)]
    value: str | None
    note: Note = None

    def to_value(self) -> MeasurementValue:
        """Convert to stored units."""
        if self.metric != MASS and self.metric not in METRICS_MM:
            if not self.metric.removeprefix(CUSTOM_PREFIX).strip():
                raise RequestInvalidError(message="Дайте заміру назву")
            if not self.metric.startswith(CUSTOM_PREFIX):
                raise RequestInvalidError(message="Невідомий замір")
        unit = "g" if self.metric == MASS else "mm"
        value = None
        if self.value is not None:
            try:
                value = kg_to_g(self.value) if unit == "g" else cm_to_mm(self.value)
            except ValueError as exc:
                raise RequestInvalidError(message="Некоректне значення заміру") from exc
            if value == 0:
                raise RequestInvalidError(message="Замір має бути більшим за нуль")
        return MeasurementValue(self.metric, value, unit, self.note)


class MeasurementsRequest(RequestDTO):
    """Values of one day."""

    date: date
    values: Annotated[list[MeasurementRequest], Field(min_length=1, max_length=30)]


class ExportFormat(StrEnum):
    """Export file format."""

    JSON = "json"
    CSV = "csv"


class StageImportRequest(RequestDTO):
    """File in base64: the body stays hashable for idempotency."""

    filename: Annotated[str, Field(min_length=1, max_length=255)]
    content_base64: Annotated[str, Field(min_length=1, max_length=7_000_000)]


class MappingRequest(RequestDTO):
    """Which exercise a spreadsheet name means."""

    name: str
    variant_id: UUID | None


class ApplyImportRequest(RequestDTO):
    """Decisions on everything doubtful."""

    year: Annotated[int | None, Field(ge=2000, le=2100)] = None
    mapping: list[MappingRequest]
    accept_inherited: bool = False
    excluded: list[str] = Field(default_factory=list)


@progress_router.get(
    "/stats/weekly", summary="Weeks", response_model=ResponseDTO[WeeklyDTO]
)
async def weekly_stats(
    period: Period, actor: FromDishka[Actor], query: FromDishka[WeeklyStatsQuery]
) -> ResponseStruct:
    """Return Monday-to-Sunday weeks."""
    return ResponseStruct(data=await query(PeriodInput(actor.owner_id, *period)))


@progress_router.get(
    "/stats/exercise",
    summary="Progress of an exercise",
    response_model=ResponseDTO[ExerciseStatsDTO],
    exceptions=[NotFoundError],
)
async def exercise_stats(
    period: Period,
    variant_id: Annotated[UUID, Query(alias="variantId")],
    actor: FromDishka[Actor],
    query: FromDishka[ExerciseStatsQuery],
    min_reps: Annotated[int, Query(alias="minReps", ge=1, le=100)] = 1,
) -> ResponseStruct:
    """Return strength and volume points."""
    return ResponseStruct(
        data=await query(
            ExerciseStatsInput(actor.owner_id, variant_id, *period, min_reps)
        )
    )


@progress_router.get(
    "/stats/comparison",
    summary="Exercises against dates",
    response_model=ResponseDTO[ComparisonDTO],
)
async def comparison(
    period: Period,
    actor: FromDishka[Actor],
    query: FromDishka[ComparisonQuery],
    program_id: Annotated[UUID | None, Query(alias="programId")] = None,
    day_key: Annotated[str | None, Query(alias="dayKey")] = None,
) -> ResponseStruct:
    """Return the spreadsheet view."""
    return ResponseStruct(
        data=await query(ComparisonInput(actor.owner_id, *period, program_id, day_key))
    )


@progress_router.get(
    "/measurements",
    summary="Measurements",
    response_model=ResponseDTO[MeasurementsDTO],
)
async def list_measurements(
    period: Period, actor: FromDishka[Actor], query: FromDishka[ListMeasurementsQuery]
) -> ResponseStruct:
    """Return values with the average mass."""
    data = await query(PeriodInput(actor.owner_id, *period))
    return ResponseStruct(data={**data, "items": [_measure(m) for m in data["items"]]})


def _measure(row: dict[str, Any]) -> dict[str, Any]:
    grams = row["unit"] == "g"
    return {
        "date": row["date"],
        "metric": row["metric_key"],
        "value": (g_to_kg if grams else mm_to_cm)(row["value_int"]),
        "unit": "kg" if grams else "cm",
        "note": row["note"],
    }


@progress_router.put(
    "/measurements",
    summary="Save the measurements of a day",
    response_model=ResponseDTO[dict],
    exceptions=[RequestInvalidError],
)
async def save_measurements(
    body: MeasurementsRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[SaveMeasurementsCommand],
) -> ResponseStruct:
    """Upsert the values."""
    return ResponseStruct(
        data=await command(
            SaveMeasurementsInput(
                key.context(actor), body.date, [v.to_value() for v in body.values]
            )
        )
    )


@progress_router.get("/export", summary="Export everything")
async def export(
    actor: FromDishka[Actor],
    query: FromDishka[ExportDataQuery],
    file_format: Annotated[ExportFormat, Query(alias="format")] = ExportFormat.JSON,
) -> Response:
    """Return a JSON document or a ZIP of CSV files."""
    document = await query(actor.owner_id)
    as_json = file_format is ExportFormat.JSON
    name = f"gymlog-{document['exported_at'][:10]}.{'json' if as_json else 'zip'}"
    return Response(
        to_json(document) if as_json else to_csv_zip(document),
        media_type="application/json" if as_json else "application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )


@progress_router.get(
    "/imports", summary="Imported files", response_model=ResponseDTO[list[dict]]
)
async def list_imports(
    actor: FromDishka[Actor], query: FromDishka[ListImportsQuery]
) -> ResponseStruct:
    """Return files with their outcome."""
    return ResponseStruct(data=[_camel(i) for i in await query(actor.owner_id)])


@progress_router.post(
    "/imports",
    summary="Preview a spreadsheet",
    status_code=status.HTTP_201_CREATED,
    response_model=ResponseDTO[dict],
    exceptions=[RequestInvalidError],
)
async def stage_import(
    body: StageImportRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[StageImportCommand],
) -> ResponseStruct:
    """Recognise the file without touching the history."""
    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except binascii.Error as exc:
        raise RequestInvalidError(message="Файл пошкоджено") from exc
    data = await command(StageImportInput(key.context(actor), body.filename, content))
    return ResponseStruct(data=_camel(data))


@progress_router.post(
    "/imports/{batch_id}/apply",
    summary="Apply a previewed file",
    response_model=ResponseDTO[dict],
    exceptions=[NotFoundError, ConflictError, RequestInvalidError],
)
async def apply_import(
    batch_id: UUID,
    body: ApplyImportRequest,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[ApplyImportCommand],
) -> ResponseStruct:
    """Create workouts from the accepted rows."""
    data = await command(
        ApplyImportInput(
            ctx=key.context(actor),
            batch_id=batch_id,
            year=body.year,
            mapping={m.name: m.variant_id for m in body.mapping},
            accept_inherited=body.accept_inherited,
            excluded=frozenset(body.excluded),
        )
    )
    return ResponseStruct(data=_camel(data))


@progress_router.post(
    "/imports/{batch_id}/revert",
    summary="Undo an import",
    response_model=ResponseDTO[dict],
    exceptions=[NotFoundError, ConflictError],
)
async def revert_import(
    batch_id: UUID,
    key: IdempotencyKey,
    actor: FromDishka[Actor],
    command: FromDishka[RevertImportCommand],
) -> ResponseStruct:
    """Remove the workouts the import created."""
    data = await command(RevertImportInput(key.context(actor), batch_id))
    return ResponseStruct(data=_camel(data))


def _camel(value: Any) -> Any:
    """Camel-case the keys of a staged document (its shape is one JSON blob)."""
    if isinstance(value, dict):
        return {_camel_key(k): _camel(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_camel(v) for v in value]
    return value


def _camel_key(key: str) -> str:
    head, *tail = key.split("_")
    return head + "".join(part.capitalize() for part in tail)
