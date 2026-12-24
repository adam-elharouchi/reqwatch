"""Digest times, in Eastern time (DESIGN.md §5.2). Pure functions."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
SLOT_TIMES = (time(9, 30), time(16, 30))


@dataclass(frozen=True, slots=True)
class Slot:
    day: date
    at: time

    @property
    def name(self) -> str:
        return f"{self.at:%H:%M}"


def latest_slot(now: datetime) -> Slot:
    """The newest digest time that has passed, so a late run still sends it."""
    local = now.astimezone(EASTERN)
    passed = [at for at in SLOT_TIMES if at <= local.time()]
    if passed:
        return Slot(local.date(), passed[-1])
    return Slot(local.date() - timedelta(days=1), SLOT_TIMES[-1])
