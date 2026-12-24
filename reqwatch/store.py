"""Save one ingest run: new, changed, closed and reposted jobs (DESIGN.md §2-§4)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from psycopg.types.json import Jsonb

from reqwatch.config import Company
from reqwatch.db import Connection
from reqwatch.dedupe import REPOST_WINDOW, Gone, find_reposts
from reqwatch.fetch import BoardResult

FIRST_RUN_WINDOW = timedelta(hours=48)
MISSES_TO_CLOSE = 3

# first_seen_at, first_seen_run_id, is_baseline and repost_of are left out of the
# update on purpose: nothing may change them after the first insert.
UPSERT = """
INSERT INTO postings (company_id, external_id, title, title_normalized, url, location_raw,
                      location_key, location_buckets, family, level, published_at, first_seen_at,
                      first_seen_run_id, last_seen_at, is_baseline, repost_of)
VALUES (%(company_id)s, %(external_id)s, %(title)s, %(title_normalized)s, %(url)s,
        %(location_raw)s, %(location_key)s, %(location_buckets)s, %(family)s, %(level)s,
        %(published_at)s, %(now)s, %(run_id)s, %(now)s, %(is_baseline)s, %(repost_of)s)
ON CONFLICT (company_id, external_id) DO UPDATE SET
  title = EXCLUDED.title, title_normalized = EXCLUDED.title_normalized, url = EXCLUDED.url,
  location_raw = EXCLUDED.location_raw, location_key = EXCLUDED.location_key,
  location_buckets = EXCLUDED.location_buckets, family = EXCLUDED.family,
  level = EXCLUDED.level, published_at = EXCLUDED.published_at,
  last_seen_at = EXCLUDED.last_seen_at, missed_runs = 0, closed_at = NULL
"""


@dataclass
class RunSummary:
    run_id: int
    status: str
    failures: dict[str, str] = field(default_factory=dict)  # company name -> reason
    new: int = 0
    baseline: int = 0  # part of `new`: already old on the company's first run, never sent
    reposted: int = 0  # part of `new`
    closed: int = 0


def start_run(conn: Connection, now: datetime) -> tuple[int, datetime | None]:
    """Open a run row. Also returns when the previous run started."""
    with conn.transaction():
        previous = conn.execute("SELECT max(started_at) AS at FROM runs").fetchone()
        run = conn.execute(
            "INSERT INTO runs (started_at) VALUES (%s) RETURNING id", [now]
        ).fetchone()
    assert previous is not None and run is not None
    return run["id"], previous["at"]


def fail_run(conn: Connection, run_id: int) -> None:
    with conn.transaction():
        conn.execute(
            "UPDATE runs SET status = 'failed', finished_at = clock_timestamp() WHERE id = %s",
            [run_id],
        )


def save_run(
    conn: Connection, run_id: int, now: datetime, results: Sequence[BoardResult]
) -> RunSummary:
    """Save every board in one transaction: a crash leaves the previous state untouched."""
    summary = RunSummary(run_id, "ok")
    failures_by_id: dict[str, str] = {}
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('reqwatch.ingest'))")
        for result in results:
            company = _sync_company(conn, result.company)
            error = result.error or _zero_jobs_error(result, company["last_job_count"])
            if error:
                failures_by_id[str(company["id"])] = error
                summary.failures[result.company.name] = error
                continue
            _save_board(conn, run_id, now, company, result)
            summary.closed += _count_misses(conn, company["id"], now, result)
        _count_new(conn, summary)
        if summary.failures:
            summary.status = "failed" if len(summary.failures) == len(results) else "partial"
        conn.execute(
            "UPDATE runs SET status = %s, company_failures = %s, finished_at = clock_timestamp()"
            " WHERE id = %s",
            [summary.status, Jsonb(failures_by_id), run_id],
        )
    return summary


def _sync_company(conn: Connection, company: Company) -> dict:
    row = conn.execute(
        "INSERT INTO companies (name, ats, token, region) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT (ats, token) DO UPDATE SET name = EXCLUDED.name, region = EXCLUDED.region"
        " RETURNING id, last_job_count, baseline_at",
        [company.name, company.ats, company.token, company.region],
    ).fetchone()
    assert row is not None
    return row


def _zero_jobs_error(result: BoardResult, last_job_count: int | None) -> str | None:
    """An empty board right after a full one is a broken fetch, not 40 closed jobs."""
    if not result.postings and last_job_count:
        return f"0 jobs, but {last_job_count} last time"
    return None


def _save_board(
    conn: Connection, run_id: int, now: datetime, company: dict, result: BoardResult
) -> None:
    reposts = find_reposts(result.postings, _gone(conn, company["id"], now, result), now)
    first_run = company["baseline_at"] is None
    rows = [
        {
            "company_id": company["id"],
            "external_id": p.external_id,
            "title": p.title,
            "title_normalized": p.title_normalized,
            "url": p.url,
            "location_raw": p.location_raw,
            "location_key": p.location_key,
            "location_buckets": list(p.location_buckets),
            "family": p.family,
            "level": p.level,
            "published_at": p.published_at,
            "now": now,
            "run_id": run_id,
            "is_baseline": first_run
            and (p.published_at is None or p.published_at < now - FIRST_RUN_WINDOW),
            "repost_of": reposts.get(p.external_id),
        }
        for p in result.postings
    ]
    if rows:
        with conn.cursor() as cursor:
            cursor.executemany(UPSERT, rows)
    conn.execute(
        "UPDATE companies SET last_job_count = %s, baseline_at = coalesce(baseline_at, %s)"
        " WHERE id = %s",
        [len(rows), now, company["id"]],
    )


def _gone(conn: Connection, company_id: int, now: datetime, result: BoardResult) -> list[Gone]:
    rows = conn.execute(
        "SELECT id, title_normalized, location_key, last_seen_at, closed_at FROM postings"
        " WHERE company_id = %s AND external_id <> ALL(%s)"
        " AND (closed_at IS NULL OR closed_at >= %s)",
        [company_id, _external_ids(result), now - REPOST_WINDOW],
    )
    return [Gone(**row) for row in rows]


def _count_misses(conn: Connection, company_id: int, now: datetime, result: BoardResult) -> int:
    """Count a miss for every open job not on the board; close it at the third in a row."""
    rows = conn.execute(
        "UPDATE postings SET missed_runs = missed_runs + 1,"
        " closed_at = CASE WHEN missed_runs + 1 >= %s THEN %s::timestamptz END"
        " WHERE company_id = %s AND closed_at IS NULL AND external_id <> ALL(%s)"
        " RETURNING closed_at IS NOT NULL AS closed",
        [MISSES_TO_CLOSE, now, company_id, _external_ids(result)],
    )
    return sum(row["closed"] for row in rows)


def _count_new(conn: Connection, summary: RunSummary) -> None:
    row = conn.execute(
        "SELECT count(*) AS new, count(*) FILTER (WHERE is_baseline) AS baseline,"
        " count(repost_of) AS reposted FROM postings WHERE first_seen_run_id = %s",
        [summary.run_id],
    ).fetchone()
    assert row is not None
    summary.new, summary.baseline, summary.reposted = row["new"], row["baseline"], row["reposted"]


def _external_ids(result: BoardResult) -> list[str]:
    return [posting.external_id for posting in result.postings]
