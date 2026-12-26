"""Clock interface: time is injected so that rules can be tested."""

from abc import abstractmethod
from datetime import datetime
from typing import Protocol


class IClock(Protocol):
    """Source of the current moment."""

    @abstractmethod
    def now(self) -> datetime:
        """Return the current UTC time."""
        ...
