"""Repost detection (DESIGN.md §4.2, ADR-0001). Pure functions."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from reqwatch.normalize import Posting

REPOST_WINDOW = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Gone:
    """A stored posting that is not on the board right now."""

    id: int
    title_normalized: str
    location_key: str
    last_seen_at: datetime
    closed_at: datetime | None  # None: missing, but not for long enough to be closed


def find_reposts(
    postings: Iterable[Posting], gone: Iterable[Gone], now: datetime
) -> dict[str, int]:
    """external_id -> id of the gone posting it repeats, for one company's board."""
    latest: dict[tuple[str, str], Gone] = {}
    for old in gone:
        if old.closed_at is not None and old.closed_at < now - REPOST_WINDOW:
            continue
        key = (old.title_normalized, old.location_key)
        if key not in latest or old.last_seen_at > latest[key].last_seen_at:
            latest[key] = old
    return {
        posting.external_id: latest[key].id
        for posting in postings
        if (key := (posting.title_normalized, posting.location_key)) in latest
    }
