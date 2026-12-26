"""Set results and how a new session's fields are prefilled."""

from __future__ import annotations

from dataclasses import asdict
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import Any

from gymlog.domain.exceptions.training import ResultInvalidError
from gymlog.domain.template import MAX_RIR

if TYPE_CHECKING:
    from collections.abc import Mapping

    from gymlog.domain.enums.training import LoadMode
    from gymlog.domain.template import PlannedSet

SOURCE_PLAN = "plan"
SOURCE_PREVIOUS = "previous"
SOURCE_RANGE_TOP = "range_top"


@dataclass
class SetResult:
    """What was actually done in a set."""

    load_g: int | None = None
    load_unknown: bool = False
    reps: int | None = None
    seconds: int | None = None
    rir: int | None = None

    def validate(self, mode: LoadMode) -> None:
        """Check the result against the load mode; blanks are not zeroes."""
        self._validate_measure(mode)
        if mode.is_loaded:
            if self.load_g is None and not self.load_unknown:
                raise ResultInvalidError(
                    message="Вкажіть вагу або позначте її як невідому"
                )
            if self.load_g is not None and self.load_unknown:
                raise ResultInvalidError(message="Вага або відома, або невідома")
        elif self.load_g is not None or self.load_unknown:
            raise ResultInvalidError(message="Для цієї вправи вага не вказується")
        if self.rir is not None and not 0 <= self.rir <= MAX_RIR:
            raise ResultInvalidError(message="RIR — ціле число від 0 до 10")

    def _validate_measure(self, mode: LoadMode) -> None:
        if mode.is_time_based:
            if self.reps is not None:
                raise ResultInvalidError(message="Для вправи на час вкажіть тривалість")
            if self.seconds is None or self.seconds <= 0:
                raise ResultInvalidError(message="Тривалість має бути більшою за нуль")
            return
        if self.seconds is not None:
            raise ResultInvalidError(
                message="Для цієї вправи вкажіть повтори, а не час"
            )
        if self.reps is None or self.reps <= 0:
            raise ResultInvalidError(message="Повтори мають бути більшими за нуль")

    def to_dict(self) -> dict[str, Any]:
        """Serialise for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> SetResult:
        """Restore from JSON storage."""
        return cls(
            **{k: raw.get(k) for k in ("load_g", "reps", "seconds", "rir")},
            load_unknown=bool(raw.get("load_unknown")),
        )


def prefill(
    planned: PlannedSet | None, previous: SetResult | None, mode: LoadMode
) -> dict[str, Any]:
    """Starting values of the input fields, each with its source.

    Every field is resolved on its own: the explicit plan wins, then the same
    row of the previous comparable session, then the top of the rep range.
    RIR is never prefilled.
    """
    draft: dict[str, Any] = {
        "load_g": None,
        "reps": None,
        "seconds": None,
        "load_source": None,
        "reps_source": None,
    }
    if mode.is_loaded:
        if planned and planned.load_g is not None:
            draft |= {"load_g": planned.load_g, "load_source": SOURCE_PLAN}
        elif previous and previous.load_g is not None:
            draft |= {"load_g": previous.load_g, "load_source": SOURCE_PREVIOUS}
    if mode.is_time_based:
        if planned and planned.seconds:
            draft |= {"seconds": planned.seconds, "reps_source": SOURCE_PLAN}
        elif previous and previous.seconds:
            draft |= {"seconds": previous.seconds, "reps_source": SOURCE_PREVIOUS}
        return draft
    reps, source = _prefill_reps(planned, previous)
    return draft | {"reps": reps, "reps_source": source}


def _prefill_reps(
    planned: PlannedSet | None, previous: SetResult | None
) -> tuple[int | None, str | None]:
    if planned and planned.reps_target is not None:
        return planned.reps_target, SOURCE_PLAN
    low = planned.reps_min if planned else None
    high = planned.reps_max if planned else None
    if low is not None and low == high:
        return low, SOURCE_PLAN
    done = previous.reps if previous else None
    if (
        done is not None
        and (low is None or done >= low)
        and (high is None or done <= high)
    ):
        return done, SOURCE_PREVIOUS
    if high is not None:
        return high, SOURCE_RANGE_TOP
    return (low, SOURCE_PLAN) if low is not None else (None, None)
