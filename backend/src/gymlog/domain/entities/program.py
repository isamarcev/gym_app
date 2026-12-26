"""Program, its revisions and round slots."""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from personal_core.domain.entity import UUIDAuditEntity

from gymlog.domain.enums.training import ProgramState
from gymlog.domain.enums.training import SlotStatus
from gymlog.domain.exceptions.training import TransitionError
from gymlog.domain.template import Template


@dataclass(eq=False)
class Program(UUIDAuditEntity):
    """A training program; its content lives in revisions."""

    owner_id: UUID
    name: str
    state: ProgramState = ProgramState.DRAFT
    revision_no: int = 1
    current_round: int = 0


@dataclass(eq=False)
class ProgramRevision(UUIDAuditEntity):
    """Immutable content of a program at some version."""

    program_id: UUID
    number: int
    name: str
    template: dict[str, Any]
    goal: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    rounds_target: int | None = None
    weekly_target: int | None = None

    def tree(self) -> Template:
        """Typed view of the stored template."""
        return Template.from_dict(self.template)


@dataclass(eq=False)
class Slot(UUIDAuditEntity):
    """A day of a particular round."""

    program_id: UUID
    revision_id: UUID
    round_no: int
    position: int
    day_key: str
    day_name: str
    status: SlotStatus = SlotStatus.PENDING
    session_id: UUID | None = None

    def skip(self) -> None:
        """Skip the day without training."""
        if self.status is not SlotStatus.PENDING:
            raise TransitionError(message="Цей день уже закрито")
        self.status = SlotStatus.SKIPPED

    def undo_skip(self) -> None:
        """Return a skipped day to the round."""
        if self.status is not SlotStatus.SKIPPED:
            raise TransitionError(message="Цей день не пропущено")
        self.status = SlotStatus.PENDING

    def complete(self, session_id: UUID) -> None:
        """Close the day with a finished session."""
        if self.status is not SlotStatus.PENDING:
            raise TransitionError(message="Цей день уже закрито")
        self.status = SlotStatus.DONE
        self.session_id = session_id
