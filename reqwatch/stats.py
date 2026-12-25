"""python -m reqwatch.stats DIR: build the public stats page (DESIGN.md §7).

Totals only: nothing here may be split by subscriber, filter or family.
"""

import argparse
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path

from reqwatch.config import load_companies
from reqwatch.db import Connection, connect
from reqwatch.digest.slots import EASTERN

STATIC = Path(__file__).parent / "web" / "static"
LATENCY_WINDOW = timedelta(days=7)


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


def load_stats(conn: Connection, companies: int, now: datetime) -> Stats:
    totals = _one(
        conn,
        "SELECT (SELECT count(*) FROM postings) AS postings,"
        " (SELECT count(*) FROM subscribers"
        "  WHERE confirmed_at IS NOT NULL AND unsubscribed_at IS NULL) AS subscribers,"
        " (SELECT count(*) FROM sends WHERE status = 'sent') AS digests",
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
    )


def _one(conn: Connection, query: str, *params: object) -> dict:
    row = conn.execute(query, params).fetchone()
    assert row is not None
    return row


def duration(value: timedelta | None) -> str:
    """The two largest units: 47 MIN, 3 H 10 MIN, 2 D 4 H."""
    if value is None:
        return "NONE YET"
    minutes = round(value.total_seconds() / 60)
    if minutes < 60:
        return f"{minutes} MIN"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} H {minutes} MIN" if minutes else f"{hours} H"
    days, hours = divmod(hours, 24)
    return f"{days} D {hours} H" if hours else f"{days} D"


def _when(moment: datetime) -> str:
    local = moment.astimezone(EASTERN)
    return f"{local:%b} {local.day}, {local.year} · {local:%H:%M} ET".upper()


def _last_run(stats: Stats) -> str:
    if stats.last_run_at is None:
        return "NONE YET"
    result = (stats.last_run_status or "").upper()
    if stats.last_run_status == "partial":
        result = f"{stats.boards_failed} BOARD{'' if stats.boards_failed == 1 else 'S'} FAILED"
    return f"{stats.last_run_at.astimezone(EASTERN):%H:%M} · {result}"


def render(stats: Stats) -> str:
    rows = [
        ("COMPANIES TRACKED", f"{stats.companies:,}"),
        ("POSTINGS SEEN", f"{stats.postings:,}"),
        ("CONFIRMED SUBSCRIBERS", f"{stats.subscribers:,}"),
        ("DIGESTS SENT", f"{stats.digests:,}"),
        ("MEDIAN ALERT LATENCY", duration(stats.alert_latency)),
        ("MEDIAN DISCOVERY DELAY", duration(stats.discovery_delay)),
        ("LAST RUN", _last_run(stats)),
    ]
    table = "\n".join(
        f'<tr><th scope="row">{escape(name)}</th><td>{escape(value)}</td></tr>'
        for name, value in rows
    )
    dateline = _when(stats.last_run_at) if stats.last_run_at else "NO RUNS YET"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reqwatch stats</title>
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="stats.css">
</head>
<body>
<main>
<h1>REQWATCH</h1>
<p class="dateline">{escape(dateline)}</p>
<p>Reqwatch reads company job boards every hour and emails the new postings twice a day.</p>
<table>
{table}
</table>
<p>Alert latency runs from when a posting was first seen to when it was emailed, over the last
7 days. Discovery delay runs from when a company published it to when it was first seen.</p>
</main>
</body>
</html>
"""


def write_site(stats: Stats, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(STATIC, out, dirs_exist_ok=True)
    (out / "index.html").write_text(render(stats), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.stats")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with connect() as conn:
        stats = load_stats(conn, len(load_companies()), datetime.now(UTC))
    write_site(stats, args.out)
    print(f"wrote {args.out / 'index.html'}")


if __name__ == "__main__":
    main()
