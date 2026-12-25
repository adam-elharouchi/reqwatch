from datetime import UTC, datetime, timedelta

from psycopg.types.json import Jsonb

from reqwatch.stats import load_stats, render

NOW = datetime(2026, 12, 28, 15, tzinfo=UTC)
HOUR = timedelta(hours=1)


def insert(conn, table, **values):
    columns, marks = ", ".join(values), ", ".join(["%s"] * len(values))
    return conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id", list(values.values())
    ).fetchone()["id"]


def test_an_empty_database_still_makes_a_page(conn):
    page = render(load_stats(conn, 70, NOW))
    assert page.count("NONE YET") == 3 and "NO RUNS YET" in page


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
    page = render(stats)
    assert "10:00 · 1 BOARD FAILED" in page and "DEC 28, 2026 · 10:00 ET" in page
    assert "@" not in page
