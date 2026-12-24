"""Raw job from any board -> Posting. Pure functions."""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from reqwatch.classify import classify
from reqwatch.locations import location_buckets, location_key
from reqwatch.sources.base import RawJob


class NormalizeError(Exception):
    """A job is missing something every posting needs."""


@dataclass(frozen=True, slots=True)
class Posting:
    ats: str
    company_token: str
    external_id: str
    title: str
    title_normalized: str
    url: str
    location_raw: str
    location_key: str
    location_buckets: tuple[str, ...]
    family: str
    level: str
    published_at: datetime | None


@dataclass(frozen=True, slots=True)
class _Fields:
    external_id: Any
    title: Any
    url: Any
    locations: list[str | None]
    published_at: datetime | None


def normalize_title(title: str) -> str:
    """Lowercase words with single spaces, so punctuation never separates two titles."""
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", title).lower()))


def _utc(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp without a timezone: {value}")
    return parsed.astimezone(UTC)


def _greenhouse_locations(raw: RawJob) -> list[str | None]:
    """Cloudflare puts "Hybrid" in the location and the cities in a custom field."""
    name = (raw.get("location") or {}).get("name")
    for extra in raw.get("metadata") or []:
        if extra.get("name") == "Job Posting Location" and isinstance(extra.get("value"), list):
            cities = [str(city) for city in extra["value"] if city]
            if cities:
                return [f"{city} ({name})" if name else city for city in cities]
    return [name]


def _greenhouse(raw: RawJob) -> _Fields:
    return _Fields(
        raw.get("id"),
        raw.get("title"),
        raw.get("absolute_url"),
        _greenhouse_locations(raw),
        _utc(raw.get("first_published")),
    )


def _lever(raw: RawJob) -> _Fields:
    categories = raw.get("categories") or {}
    created_ms = raw.get("createdAt")
    return _Fields(
        raw.get("id"),
        raw.get("text"),
        raw.get("hostedUrl"),
        categories.get("allLocations") or [categories.get("location")],
        datetime.fromtimestamp(created_ms / 1000, UTC) if created_ms else None,
    )


def _ashby(raw: RawJob) -> _Fields:
    secondary = raw.get("secondaryLocations") or []
    return _Fields(
        raw.get("id"),
        raw.get("title"),
        raw.get("jobUrl"),
        [raw.get("location"), *(place.get("location") for place in secondary)],
        _utc(raw.get("publishedAt")),
    )


_READERS: dict[str, Callable[[RawJob], _Fields]] = {
    "greenhouse": _greenhouse,
    "lever": _lever,
    "ashby": _ashby,
}


def normalize(ats: str, company_token: str, raw: RawJob) -> Posting:
    try:
        fields = _READERS[ats](raw)
    except (TypeError, ValueError, AttributeError) as exc:
        raise NormalizeError(f"job {raw.get('id')!r}: {exc}") from exc
    title = " ".join(str(fields.title or "").split())
    url = str(fields.url or "")
    if not fields.external_id or not title or not url.startswith(("https://", "http://")):
        raise NormalizeError(f"job {raw.get('id')!r}: missing id, title or absolute URL")
    location_raw = " | ".join(place.strip() for place in fields.locations if place)
    family, level = classify(title)
    return Posting(
        ats=ats,
        company_token=company_token,
        external_id=str(fields.external_id),
        title=title,
        title_normalized=normalize_title(title),
        url=url,
        location_raw=location_raw,
        location_key=location_key(location_raw),
        location_buckets=location_buckets(location_raw),
        family=family,
        level=level,
        published_at=fields.published_at,
    )
