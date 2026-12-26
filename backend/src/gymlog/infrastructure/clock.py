"""System clock."""

from datetime import UTC
from datetime import datetime

from gymlog.application.interfaces.clock import IClock


class SystemClock(IClock):
    """Real time."""

    def now(self) -> datetime:
        """Return the current UTC time."""
        return datetime.now(UTC)
