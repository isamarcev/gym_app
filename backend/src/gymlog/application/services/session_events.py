"""Typed events of an open or finished workout."""

from dataclasses import dataclass
from dataclasses import field
from uuid import UUID

from gymlog.domain.enums.training import SetKind
from gymlog.domain.results import SetResult


@dataclass
class EditDraft:
    """Typed but not confirmed values."""

    set_id: UUID
    draft: SetResult


@dataclass
class ConfirmSet:
    """A row is done with exactly these values."""

    set_id: UUID
    actual: SetResult


@dataclass
class UndoSet:
    """Return a row to pending."""

    set_id: UUID


@dataclass
class SkipSet:
    """Close a row without a result."""

    set_id: UUID


@dataclass
class AddSet:
    """Extra row; its id is issued by the client."""

    item_id: UUID
    set_id: UUID
    kind: SetKind = SetKind.WORK
    draft: SetResult = field(default_factory=SetResult)


@dataclass
class AddItem:
    """Extra exercise; ids are issued by the client."""

    item_id: UUID
    variant_id: UUID
    set_ids: list[UUID]


@dataclass
class ReplaceItem:
    """Another exercise instead of the open rows."""

    item_id: UUID
    new_item_id: UUID
    variant_id: UUID
    set_ids: list[UUID]


@dataclass
class ReorderItems:
    """New order of the cards."""

    item_ids: list[UUID]


@dataclass
class EditNote:
    """Note of a card, or of the session when there is no card."""

    note: str | None
    item_id: UUID | None = None


@dataclass
class Finish:
    """Close the workout."""

    skip_remaining: bool = False
    note: str | None = None
    wellbeing: int | None = None
    knee_note: str | None = None


@dataclass
class Cancel:
    """Drop the workout."""


@dataclass
class CorrectResult:
    """Fix a fact after the finish."""

    set_id: UUID
    actual: SetResult
    reason: str


SessionEvent = (
    EditDraft
    | ConfirmSet
    | UndoSet
    | SkipSet
    | AddSet
    | AddItem
    | ReplaceItem
    | ReorderItems
    | EditNote
    | Finish
    | Cancel
    | CorrectResult
)
