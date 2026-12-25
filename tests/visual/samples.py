"""Write a made-up digest and landing page to screenshots/, for `npm run shots`."""

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from reqwatch.digest.build import build_digest
from reqwatch.digest.slots import Slot
from reqwatch.match import Listing
from reqwatch.page import write_site
from reqwatch.stats import Arrival, Board, Stats

OUT = Path(__file__).resolve().parent.parent.parent / "screenshots"
NOW = datetime(2026, 12, 28, 14, 40, tzinfo=UTC)


def listing(number: int, company: str, title: str, place: str, age: timedelta, **changes):
    values = {
        "id": number,
        "company": company,
        "ats": "greenhouse",
        "title": title,
        "url": f"https://example.com/jobs/{number}",
        "location_raw": place,
        "location_buckets": ("BOSTON",),
        "family": "DATA_ANALYTICS",
        "level": "NEW_GRAD",
        "published_at": NOW - age,
        "first_seen_at": NOW - age,
        "is_repost": False,
    }
    return Listing(**(values | changes))


SAMPLE = [
    listing(1, "Example Co", "Data Analyst, New Grad", "Boston, MA", timedelta(minutes=47)),
    listing(
        2,
        "Example Co",
        "Associate, Go-to-Market Analytics and Revenue Operations (2027 Start)",
        "New York, NY | San Francisco, CA | Chicago, IL | Austin, TX | Remote - US",
        timedelta(hours=5),
    ),
    listing(
        3,
        "Sample Inc",
        "Analytics Associate",
        "Remote - US",
        timedelta(hours=3),
        ats="ashby",
        is_repost=True,
        published_at=datetime(2026, 12, 21, 15, tzinfo=UTC),
    ),
    listing(4, "Test Labs", "Junior Data Scientist", "Boston, MA", timedelta(days=2), ats="lever"),
]

KINDS = ("Co", "Labs", "Bank", "Health")
TITLES = [
    "Data Analyst, New Grad",
    "Associate, Go-to-Market Analytics and Revenue Operations (2027 Start)",
    "Product Designer",
    "Software Engineer, Payments",
    "Strategy and Operations Associate",
]

if __name__ == "__main__":
    digest = build_digest(SAMPLE, Slot(date(2026, 12, 28), time(9, 30)), NOW, "admin@example.com")
    assert digest is not None
    OUT.mkdir(exist_ok=True)
    (OUT / "digest.html").write_text(digest.html, encoding="utf-8")
    (OUT / "digest.txt").write_text(digest.text, encoding="utf-8")
    hours = timedelta(hours=1)
    latency = 3 * hours + timedelta(minutes=10)
    stats = Stats(12, 20463, 1, 6, latency, 9 * hours, NOW, "partial", 1, NOW - 90 * hours)
    companies = [f"{first} {last}" for first in ("Example", "Sample", "Test") for last in KINDS]
    jobs = zip(companies, TITLES * 2, strict=False)
    arrivals = [
        Arrival(name, title, "Boston, MA", "https://example.com/jobs/1", NOW - i * hours)
        for i, (name, title) in enumerate(jobs)
    ]
    write_site(stats, Board(arrivals, frozenset(companies[:5])), companies, OUT / "site")
