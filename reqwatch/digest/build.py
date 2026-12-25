"""Chosen listings -> a finished email (DESIGN.md §6.6). Pure functions."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import groupby

from reqwatch.digest import render
from reqwatch.digest.slots import EASTERN, Slot
from reqwatch.match import Listing

STALE_AFTER = timedelta(hours=24)
PLACES_SHOWN = 3
COMPANIES_IN_SUBJECT = 3

FAMILY_LABELS = {
    "DATA_ANALYTICS": "Data & analytics",
    "STRATEGY_OPS": "Strategy & operations",
    "FINANCE": "Finance",
    "PRODUCT": "Product",
}
LEVEL_LABELS = {
    "INTERN": "internship",
    "NEW_GRAD": "new grad",
    "MID": "no level given",
    "SENIOR": "senior",
}
ATS_LABELS = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby"}


@dataclass(frozen=True, slots=True)
class Digest:
    subject: str
    text: str
    html: str


def build_digest(
    listings: Sequence[Listing], slot: Slot, now: datetime, unsubscribe_to: str
) -> Digest | None:
    """None when there is nothing to send: an empty digest never exists."""
    if not listings:
        return None
    count = f"{len(listings)} new job{'' if len(listings) == 1 else 's'}"
    groups = _groups(listings, now)
    page = render.Page(
        date=f"{slot.day:%A, %B} {slot.day.day}",
        time=slot.name,
        headline=f"{count} landed",
        groups=groups,
        unsubscribe_url=f"mailto:{unsubscribe_to}?subject=UNSUBSCRIBE",
    )
    return Digest(
        subject=f"{count}: {_companies([group.company for group in groups])}",
        text=render.text(page),
        html=render.html(page),
    )


def _companies(names: list[str]) -> str:
    """Lyft / Lyft and OpenAI / Lyft, OpenAI, Ramp and 2 more"""
    shown, more = names[:COMPANIES_IN_SUBJECT], len(names) - COMPANIES_IN_SUBJECT
    if more > 0:
        return f"{', '.join(shown)} and {more} more"
    return " and ".join(filter(None, [", ".join(shown[:-1]), shown[-1]]))


def _groups(listings: Sequence[Listing], now: datetime) -> list[render.Group]:
    ordered = sorted(listings, key=lambda x: x.company.casefold())  # stable: keeps newest first
    return [
        render.Group(company, [_row(listing, now) for listing in group])
        for company, group in groupby(ordered, key=lambda x: x.company)
    ]


def _row(listing: Listing, now: datetime) -> render.Row:
    age = now - listing.first_seen_at
    published = listing.published_at
    was_old = published is not None and listing.first_seen_at - published > STALE_AFTER
    return render.Row(
        title=" ".join(listing.title.split()),
        url=listing.url,
        place=short_location(listing.location_raw),
        clock=f"{listing.first_seen_at.astimezone(EASTERN):%H:%M}",
        age=ago(age),
        stale=age > STALE_AFTER,
        repost=listing.is_repost,
        details=f"{FAMILY_LABELS[listing.family]}, {LEVEL_LABELS[listing.level]}",
        published=_published(published, now) if published and was_old else "",
        source=ATS_LABELS[listing.ats],
    )


def ago(age: timedelta) -> str:
    minutes = max(1, int(age.total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 24 * 60:
        return f"{minutes // 60} h ago"
    days = minutes // (24 * 60)
    return f"{days} day{'' if days == 1 else 's'} ago"


def short_location(raw: str) -> str:
    """Some jobs list 20 places. Show the first few and count the rest."""
    places = list(dict.fromkeys(p.strip() for p in re.split(r"[|;]", raw) if p.strip()))
    if len(places) <= PLACES_SHOWN:
        return "; ".join(places)
    return "; ".join(places[:PLACES_SHOWN]) + f" +{len(places) - PLACES_SHOWN} more"


def _published(published: datetime, now: datetime) -> str:
    day = published.astimezone(EASTERN).date()
    same_year = day.year == now.astimezone(EASTERN).year
    return _day(day) if same_year else f"{_day(day)}, {day.year}"


def _day(day) -> str:
    return f"{day:%b} {day.day}"
