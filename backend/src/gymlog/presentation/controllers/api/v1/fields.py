"""Shared request fields and response shapes."""

from datetime import date
from datetime import datetime
from typing import Annotated
from typing import Any
from uuid import UUID

from personal_core.presentation.dto import DTO
from pydantic import AliasChoices
from pydantic import BeforeValidator
from pydantic import ConfigDict
from pydantic import Field

from gymlog.domain.enums.training import CountMode
from gymlog.domain.enums.training import LoadMode
from gymlog.domain.enums.training import ProgramState
from gymlog.domain.enums.training import SessionSource
from gymlog.domain.enums.training import SessionStatus
from gymlog.domain.enums.training import SetKind
from gymlog.domain.enums.training import SetStatus
from gymlog.domain.enums.training import SlotStatus
from gymlog.domain.results import SetResult
from gymlog.domain.units import kg_to_g

MAX_REPS = 1000
MAX_SECONDS = 24 * 3600


def _grams(raw: object) -> int | None:
    return None if raw is None else kg_to_g(raw)


LoadKg = Annotated[
    int | None,
    BeforeValidator(_grams, json_schema_input_type=str | None),
    Field(validation_alias=AliasChoices("loadKg", "load_kg")),
]
"""Kilograms as a decimal string on the wire, grams in the code."""

Name = Annotated[str, Field(min_length=1, max_length=200)]
Note = Annotated[str | None, Field(max_length=2000)]
Reps = Annotated[int | None, Field(ge=1, le=MAX_REPS, strict=True)]
Seconds = Annotated[int | None, Field(ge=1, le=MAX_SECONDS, strict=True)]
Rest = Annotated[int | None, Field(ge=0, le=3600, strict=True)]
Rir = Annotated[int | None, Field(ge=0, le=10, strict=True)]


class RequestDTO(DTO):
    """Request body: unknown fields are an error, not a silent loss."""

    model_config = ConfigDict(extra="forbid")


class ResultRequest(RequestDTO):
    """A set result."""

    load_g: LoadKg = None
    load_unknown: bool = False
    reps: Reps = None
    seconds: Seconds = None
    rir: Rir = None

    def to_result(self) -> SetResult:
        """Convert to the domain value."""
        return SetResult(
            load_g=self.load_g,
            load_unknown=self.load_unknown,
            reps=self.reps,
            seconds=self.seconds,
            rir=self.rir,
        )


class PlannedSetDTO(DTO):
    """Planned row."""

    key: str
    kind: SetKind
    load_kg: str | None
    reps_min: int | None
    reps_max: int | None
    reps_target: int | None
    seconds: int | None
    rest_s: int | None
    rir_target: int | None


class ResultDTO(DTO):
    """Draft or actual values of a row."""

    load_kg: str | None = None
    load_unknown: bool = False
    reps: int | None = None
    seconds: int | None = None
    rir: int | None = None
    load_source: str | None = None
    reps_source: str | None = None


class KindResultDTO(ResultDTO):
    """Result with the kind of its row."""

    kind: SetKind


class SummaryDTO(DTO):
    """Totals of a workout."""

    work_sets: int
    cardio_seconds: int
    planned_sets: int
    planned_done: int
    in_range: int
    extra_sets: int
    substituted_sets: int


class SessionHeaderDTO(DTO):
    """Workout without cards."""

    id: UUID
    version: int
    status: SessionStatus
    source: SessionSource
    name: str
    program_id: UUID | None
    program_name: str | None
    revision_no: int | None
    day_key: str | None
    local_date: date
    started_at: datetime
    ended_at: datetime | None
    duration_s: int | None
    note: str | None
    wellbeing: int | None
    knee_note: str | None
    exercise_names: list[str]
    summary: SummaryDTO


class PreviousDTO(DTO):
    """Previous comparable workout."""

    session_id: UUID
    date: date
    sets: list[KindResultDTO]


class SetDTO(DTO):
    """Row of a card."""

    id: UUID
    position: int
    kind: SetKind
    status: SetStatus
    planned: PlannedSetDTO | None
    draft: ResultDTO | None
    actual: ResultDTO | None
    confirmed_at: datetime | None


class ItemDTO(DTO):
    """Exercise card."""

    id: UUID
    variant_id: UUID
    name: str
    mode: LoadMode
    count_mode: CountMode
    equipment_key: str
    step_kg: str
    position: int
    rest_s: int | None
    note: str | None
    plan_note: str | None
    alternatives: list[UUID]
    template_item_key: str | None
    replaces_item_id: UUID | None
    previous: PreviousDTO | None
    sets: list[SetDTO]


class SessionDTO(SessionHeaderDTO):
    """Full workout."""

    items: list[ItemDTO]


class ExerciseDTO(DTO):
    """Exercise variant."""

    id: UUID
    name: str
    mode: LoadMode
    count_mode: CountMode
    equipment_key: str
    muscle_group: str
    step_kg: str
    aliases: list[str]
    archived: bool
    is_custom: bool


class ProgramSummaryDTO(DTO):
    """Program without content."""

    id: UUID
    name: str
    state: ProgramState
    revision_no: int
    current_round: int
    goal: str | None
    starts_on: date | None
    ends_on: date | None
    rounds_target: int | None
    weekly_target: int | None
    day_names: list[str]


class TemplateItemDTO(DTO):
    """Exercise of a day."""

    key: str
    variant_id: UUID
    rest_s: int | None
    planned_time_s: int | None
    note: str | None
    alternatives: list[UUID]
    sets: list[PlannedSetDTO]


class TemplateDayDTO(DTO):
    """Day of a program."""

    key: str
    name: str
    note: str | None
    estimated_seconds: int
    items: list[TemplateItemDTO]


class ProgramDTO(ProgramSummaryDTO):
    """Program with content."""

    days: list[TemplateDayDTO]


class DaySlotDTO(DTO):
    """Day of the current round."""

    id: UUID
    day_key: str
    day_name: str
    position: int
    status: SlotStatus
    session_id: UUID | None
    exercise_count: int
    set_count: int
    estimated_seconds: int
    note: str | None


class WeeklySummaryDTO(DTO):
    """Progress of the current week."""

    start: date
    sessions: int
    target: int | None
    work_sets: int
    cardio_seconds: int


class TodayDTO(DTO):
    """The "Today" screen."""

    date: date
    active_session: SessionHeaderDTO | None
    program: ProgramSummaryDTO | None
    next_slot: DaySlotDTO | None
    available_days: list[DaySlotDTO]
    round_complete: bool
    weekly_summary: WeeklySummaryDTO


class MeDTO(DTO):
    """Profile."""

    id: UUID
    full_name: str
    timezone: str
    settings: dict[str, Any]
    csrf_token: str
