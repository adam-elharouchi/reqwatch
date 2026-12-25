from datetime import UTC, datetime, timedelta

from psycopg.types.json import Jsonb

from reqwatch.page import render
from reqwatch.stats import load_board, load_stats

NOW = datetime(2026, 12, 28, 15, tzinfo=UTC)
HOUR = timedelta(hours=1)


def insert(conn, table, **values):
    columns, marks = ", ".join(values), ", ".join(["%s"] * len(values))
    return conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id", list(values.values())
    ).fetchone()["id"]


def test_an_empty_database_still_makes_a_page(conn):
    page = render(load_stats(conn, 70, NOW), load_board(conn, NOW), ["Example Co"])
    assert page.count("None yet") == 3 and "Waiting for the first new job" in page


def test_totals_and_medians(conn):
    run = insert(
        conn,
        "runs",
        started_at=NOW,
        finished_at=NOW,
        status="partial",
        company_failures=Jsonb({"1": "timeout"}),
    )
    insert(conn, "runs", started_at=NOW)  # still running: not the last run
    start = NOW - 30 * 24 * HOUR
    company = insert(conn, "companies", name="A", ats="ashby", token="a", baseline_at=start)

    def posting(name, first_seen, published):
        return insert(
            conn,
            "postings",
            company_id=company,
            external_id=name,
            title="t",
            title_normalized="t",
            url="u",
            location_raw="l",
            location_key="l",
            location_buckets=["NYC"],
            family="FINANCE",
            level="MID",
            published_at=published,
            first_seen_at=first_seen,
            first_seen_run_id=run,
            last_seen_at=first_seen,
        )

    posting("first run", start, start - 500 * HOUR)  # left out of the discovery delay
    old = posting("old", NOW - 20 * 24 * HOUR, NOW - 20 * 24 * HOUR - HOUR)
    a = posting("a", NOW - 4 * HOUR, NOW - 6 * HOUR)
    b = posting("b", NOW - 2 * HOUR, NOW - 5 * HOUR)

    reader = insert(conn, "subscribers", email="r@example.com", email_hash="1", confirmed_at=NOW)
    insert(conn, "subscribers", email="u@example.com", email_hash="2")
    insert(conn, "subscribers", email_hash="3", confirmed_at=NOW, unsubscribed_at=NOW)

    def digest(day, status, ids, sent_at):
        insert(
            conn,
            "sends",
            subscriber_id=reader,
            digest_date=day,
            slot="09:30",
            idempotency_key=day,
            window_end=NOW,
            posting_ids=ids,
            subject="",
            html_body="",
            text_body="",
            status=status,
            created_at=NOW,
            sent_at=sent_at,
        )

    digest("2026-12-28", "sent", [a, b], NOW)
    digest("2026-12-10", "sent", [old], NOW - 18 * 24 * HOUR)  # outside the 7 days
    digest("2026-12-11", "empty", [], None)

    stats = load_stats(conn, 70, NOW)
    assert (stats.postings, stats.subscribers, stats.digests) == (4, 1, 2)
    assert stats.alert_latency == 3 * HOUR
    assert stats.discovery_delay == 2 * HOUR
    page = render(stats, load_board(conn, NOW), ["A"])
    assert "Dec 28, 10:00 ET, 1 board failed" in page
    assert "jobs seen since December 28, 2026" in page
    assert "example.com" not in page  # no subscriber address


def test_board_shows_each_companys_newest_open_job(conn):
    run = insert(conn, "runs", started_at=NOW, finished_at=NOW, status="ok")

    def company(name, baseline):
        return insert(conn, "companies", name=name, ats="ashby", token=name, baseline_at=baseline)

    def posting(owner, title, seen, **changes):
        values = dict(
            company_id=owner,
            external_id=title,
            title=title,
            title_normalized=title,
            url="https://example.com",
            location_raw="l",
            location_key="l",
            location_buckets=["NYC"],
            family="FINANCE",
            level="MID",
            first_seen_at=seen,
            first_seen_run_id=run,
            last_seen_at=seen,
        )
        insert(conn, "postings", **(values | changes))

    old, joined = company("Old", NOW - 900 * HOUR), company("Joined", NOW - 2 * HOUR)
    quiet = company("Quiet", NOW - 900 * HOUR)
    posting(old, "older", NOW - 5 * HOUR)
    posting(old, "newest", NOW - HOUR)
    posting(old, "closed", NOW, closed_at=NOW)
    posting(old, "already up", NOW, is_baseline=True)
    posting(joined, "from the first run", NOW - 2 * HOUR)
    posting(quiet, "days ago", NOW - 60 * HOUR)

    board = load_board(conn, NOW)
    assert [a.title for a in board.arrivals] == ["newest", "from the first run", "days ago"]
    assert board.fresh == {"Old"}
