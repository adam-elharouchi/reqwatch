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

FAMILY_LABELS = {
    "DATA_ANALYTICS": "DATA & ANALYTICS",
    "STRATEGY_OPS": "STRATEGY & OPERATIONS",
    "FINANCE": "FINANCE",
    "PRODUCT": "PRODUCT",
}
LEVEL_LABELS = {"INTERN": "INTERN", "NEW_GRAD": "NEW GRAD", "MID": "MID", "SENIOR": "SENIOR"}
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
    count = f"{len(listings)} NEW POSTING{'' if len(listings) == 1 else 'S'}"
    families = [
        label for family, label in FAMILY_LABELS.items() if family in {x.family for x in listings}
    ]
    page = render.Page(
        dateline=f"{slot.day:%A, %B} {slot.day.day}, {slot.day.year} · {slot.name} ET".upper(),
        count=count,
        groups=_groups(listings, now),
        unsubscribe_url=f"mailto:{unsubscribe_to}?subject=UNSUBSCRIBE",
    )
    return Digest(
        subject=f"{count} · {', '.join(families)} · {_day(slot.day)}, {slot.name}",
        text=render.text(page),
        html=render.html(page),
    )


def _groups(listings: Sequence[Listing], now: datetime) -> list[render.Group]:
    ordered = sorted(listings, key=lambda x: x.company.casefold())  # stable: keeps newest first
    return [
        render.Group(company.upper(), [_row(listing, now) for listing in group])
        for company, group in groupby(ordered, key=lambda x: x.company)
    ]


def _row(listing: Listing, now: datetime) -> render.Row:
    label = f"{FAMILY_LABELS[listing.family]} · {LEVEL_LABELS[listing.level]}"
    age = now - listing.first_seen_at
    published = listing.published_at
    was_old = published is not None and listing.first_seen_at - published > STALE_AFTER
    return render.Row(
        label=f"{label} · REPOSTED" if listing.is_repost else label,
        title=f"{listing.title} — {listing.company}",
        url=listing.url,
        location=short_location(listing.location_raw),
        first_seen=f"FIRST SEEN {ago(age)}",
        stale=age > STALE_AFTER,
        published=f"PUBLISHED {_published(published, now)}" if published and was_old else "",
        source=ATS_LABELS[listing.ats],
    )


def ago(age: timedelta) -> str:
    minutes = max(1, int(age.total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} MIN AGO"
    if minutes < 24 * 60:
        return f"{minutes // 60} H AGO"
    return f"{minutes // (24 * 60)} D AGO"


def short_location(raw: str) -> str:
    """Some jobs list 20 places. Show the first few and count the rest."""
    places = list(dict.fromkeys(p.strip() for p in re.split(r"[|;]", raw) if p.strip()))
    if len(places) <= PLACES_SHOWN:
        return " / ".join(places)
    return " / ".join(places[:PLACES_SHOWN]) + f" +{len(places) - PLACES_SHOWN} MORE"


def _published(published: datetime, now: datetime) -> str:
    day = published.astimezone(EASTERN).date()
    same_year = day.year == now.astimezone(EASTERN).year
    return _day(day) if same_year else f"{_day(day)}, {day.year}"


def _day(day) -> str:
    return f"{day:%b} {day.day}".upper()
