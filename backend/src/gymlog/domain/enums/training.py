"""Training enums."""

from enum import StrEnum


class LoadMode(StrEnum):
    """What the number in the "kg" field means (glossary: спосіб обліку)."""

    BAR_TOTAL = "bar_total"
    PLATES_ONLY = "plates_only"
    PAIR_EACH = "pair_each"
    MACHINE = "machine"
    ASSISTANCE = "assistance"
    BODYWEIGHT = "bodyweight"
    TIMED = "timed"
    CARDIO = "cardio"

    @property
    def is_loaded(self) -> bool:
        """Whether a weight belongs to the set."""
        return self not in {LoadMode.BODYWEIGHT, LoadMode.TIMED, LoadMode.CARDIO}

    @property
    def is_time_based(self) -> bool:
        """Whether the set is measured in seconds instead of reps."""
        return self in {LoadMode.TIMED, LoadMode.CARDIO}


class CountMode(StrEnum):
    """How reps are counted."""

    SIMULTANEOUS = "simultaneous"
    PER_SIDE = "per_side"


class SetKind(StrEnum):
    """Kind of a set."""

    WARMUP = "warmup"
    WORK = "work"
    CARDIO = "cardio"


class SetStatus(StrEnum):
    """Status of a set inside a session."""

    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"
    REPLACED = "replaced"


class SessionStatus(StrEnum):
    """Status of a training session."""

    ACTIVE = "active"
    FINISHED = "finished"
    CANCELED = "canceled"


class SessionSource(StrEnum):
    """Where the session came from."""

    APP = "app"
    IMPORT = "import"


class ProgramState(StrEnum):
    """Lifecycle of a program."""

    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class SlotStatus(StrEnum):
    """Status of a day inside a round."""

    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"
