"""Which postings a reader wants (DESIGN.md §5). Pure functions."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime

DIGEST_LIMIT = 25


@dataclass(frozen=True, slots=True)
class Filters:
    families: frozenset[str]
    levels: frozenset[str]
    buckets: frozenset[str]

    def match(self, family: str, level: str, buckets: Collection[str]) -> bool:
        return (
            family in self.families
            and level in self.levels
            and not self.buckets.isdisjoint(buckets)
        )


@dataclass(frozen=True, slots=True)
class Listing:
    """A stored posting, with what an email needs to show it."""

    id: int
    company: str
    ats: str
    title: str
    url: str
    location_raw: str
    location_buckets: tuple[str, ...]
    family: str
    level: str
    published_at: datetime | None
    first_seen_at: datetime
    is_repost: bool


def choose(
    filters: Filters, listings: Iterable[Listing], limit: int = DIGEST_LIMIT
) -> list[Listing]:
    """The newest matches. Anything over the limit is not carried over."""
    matches = [x for x in listings if filters.match(x.family, x.level, x.location_buckets)]
    matches.sort(key=_newest_first)
    return matches[:limit]


def _newest_first(listing: Listing) -> tuple[float, float, int]:
    published = listing.published_at.timestamp() if listing.published_at else 0.0
    return -listing.first_seen_at.timestamp(), -published, -listing.id
