"""python -m reqwatch.stats DIR: build the public page (DESIGN.md §7).

It shows totals and the newest jobs across all companies. Nothing here may depend on a
subscriber or a filter: the page must not show what anyone is looking for.
"""

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from reqwatch.config import load_companies
from reqwatch.db import Connection, connect

LATENCY_WINDOW = timedelta(days=7)
FRESH = timedelta(hours=24)


@dataclass(frozen=True, slots=True)
class Stats:
    companies: int
    postings: int
    subscribers: int
    digests: int
    alert_latency: timedelta | None  # sent - first seen, last 7 days
    discovery_delay: timedelta | None  # first seen - published
    last_run_at: datetime | None
    last_run_status: str | None
    boards_failed: int
    watching_since: datetime | None


@dataclass(frozen=True, slots=True)
class Arrival:
    company: str
    title: str
    place: str
    url: str
    first_seen_at: datetime


@dataclass(frozen=True, slots=True)
class Board:
    arrivals: list[Arrival]  # each company's newest open job, newest first
    fresh: frozenset[str]  # companies with a new job in the last 24 hours


def load_stats(conn: Connection, companies: int, now: datetime) -> Stats:
    totals = _one(
        conn,
        "SELECT (SELECT count(*) FROM postings) AS postings,"
        " (SELECT count(*) FROM subscribers"
        "  WHERE confirmed_at IS NOT NULL AND unsubscribed_at IS NULL) AS subscribers,"
        " (SELECT count(*) FROM sends WHERE status = 'sent') AS digests,"
        " (SELECT min(started_at) FROM runs) AS since",
    )
    latency = _one(
        conn,
        "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY s.sent_at - p.first_seen_at) AS median"
        " FROM sends s JOIN postings p ON p.id = ANY(s.posting_ids)"
        " WHERE s.status = 'sent' AND s.sent_at > %s",
        now - LATENCY_WINDOW,
    )
    # A company's first run says when we started watching, not how fast we found a job.
    delay = _one(
        conn,
        "SELECT percentile_cont(0.5) WITHIN GROUP"
        " (ORDER BY greatest(p.first_seen_at - p.published_at, interval '0')) AS median"
        " FROM postings p JOIN companies c ON c.id = p.company_id"
        " WHERE p.first_seen_at > c.baseline_at AND p.published_at IS NOT NULL",
    )
    run = conn.execute(
        "SELECT started_at, status, (SELECT count(*) FROM jsonb_object_keys(company_failures))"
        " AS boards_failed FROM runs WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return Stats(
        companies=companies,
        postings=totals["postings"],
        subscribers=totals["subscribers"],
        digests=totals["digests"],
        alert_latency=latency["median"],
        discovery_delay=delay["median"],
        last_run_at=run["started_at"] if run else None,
        last_run_status=run["status"] if run else None,
        boards_failed=run["boards_failed"] if run else 0,
        watching_since=totals["since"],
    )


def load_board(conn: Connection, now: datetime) -> Board:
    """Jobs that were already up when we started watching a company are left out."""
    rows = conn.execute(
        "SELECT * FROM (SELECT DISTINCT ON (c.id) c.name AS company, p.title,"
        " p.location_raw AS place, p.url, p.first_seen_at, p.published_at, c.baseline_at"
        " FROM postings p JOIN companies c ON c.id = p.company_id"
        " WHERE NOT p.is_baseline AND p.closed_at IS NULL"
        " ORDER BY c.id, p.first_seen_at DESC, p.published_at DESC NULLS LAST, p.id DESC) newest"
        " ORDER BY first_seen_at DESC, published_at DESC NULLS LAST, company"
    ).fetchall()
    arrivals = [
        Arrival(row["company"], row["title"], row["place"], row["url"], row["first_seen_at"])
        for row in rows
    ]
    # A company's first run finds everything at once, so it says nothing about today.
    fresh = frozenset(
        row["company"]
        for row in rows
        if row["first_seen_at"] > max(now - FRESH, row["baseline_at"])
    )
    return Board(arrivals, fresh)


def _one(conn: Connection, query: str, *params: object) -> dict:
    row = conn.execute(query, params).fetchone()
    assert row is not None
    return row


def main() -> None:
    from reqwatch.page import write_site

    parser = argparse.ArgumentParser(prog="python -m reqwatch.stats")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    companies = [company.name for company in load_companies()]
    now = datetime.now(UTC)
    with connect() as conn:
        stats, board = load_stats(conn, len(companies), now), load_board(conn, now)
    write_site(stats, board, companies, args.out)
    print(f"wrote {args.out / 'index.html'}")


if __name__ == "__main__":
    main()
