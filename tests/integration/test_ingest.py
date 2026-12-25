"""I1 and I2 from DESIGN.md §9, on the real Stripe, Palantir and Ramp snapshots."""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from reqwatch import ingest
from reqwatch.config import Company
from reqwatch.db.migrate import migrate
from reqwatch.fetch import read_boards
from reqwatch.sources import FetchError
from reqwatch.store import fail_run, save_run, start_run

BOARDS = Path(__file__).parent.parent / "fixtures" / "boards"
STRIPE = Company("Stripe", "greenhouse", "stripe")
PALANTIR = Company("Palantir", "lever", "palantir")
RAMP = Company("Ramp", "ashby", "ramp")
COMPANIES = [STRIPE, PALANTIR, RAMP]
T0 = datetime(2026, 12, 24, 0, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)


class SavedBoards:
    """Answers like the job boards would, from a dict of ats -> payload."""

    def __init__(self, payloads):
        self.payloads = payloads

    def get_json(self, url):
        ats = next(name for name in ("greenhouse", "lever", "ashby") if name in url)
        payload = self.payloads[ats]
        if isinstance(payload, Exception):
            raise payload
        return payload


@pytest.fixture
def boards():
    return {
        ats: json.loads((BOARDS / f"{ats}-t0.json").read_text(encoding="utf-8"))
        for ats in ("greenhouse", "lever", "ashby")
    }


def run(conn, payloads, now, companies=COMPANIES):
    run_id, _ = start_run(conn, now)
    return save_run(conn, run_id, now, list(read_boards(SavedBoards(payloads), companies)))


def one(conn, query, *params):
    return conn.execute(query, params).fetchone()


def posting(conn, external_id):
    return one(conn, "SELECT * FROM postings WHERE external_id = %s", external_id)


def test_migrations_apply_once(conn):
    assert migrate(conn) == []


def test_i1_same_snapshot_twice_adds_nothing(conn, boards):
    first = run(conn, boards, T0)
    assert (first.status, first.new, first.closed) == ("ok", 726 + 315 + 178, 0)
    before = conn.execute("SELECT * FROM postings ORDER BY id").fetchall()

    second = run(conn, boards, T0 + HOUR)
    assert (second.status, second.new, second.reposted, second.closed) == ("ok", 0, 0, 0)
    after = conn.execute("SELECT * FROM postings ORDER BY id").fetchall()
    assert [row | {"last_seen_at": None} for row in before] == [
        row | {"last_seen_at": None} for row in after
    ]


def test_i2_a_real_day_of_changes(conn, boards):
    """Dec 23 19:00 -> Dec 24 21:31. Expected lists read from the raw files by hand."""
    run(conn, boards, T0)
    t1 = {
        ats: json.loads((BOARDS / f"{ats}-t1.json").read_text(encoding="utf-8")) for ats in boards
    }
    first, second, third = (run(conn, t1, T0 + HOUR * n) for n in (1, 2, 3))
    assert [(s.new, s.reposted, s.closed) for s in (first, second, third)] == [
        (1, 0, 0),
        (0, 0, 0),
        (0, 0, 5),
    ]
    assert posting(conn, "8351504")["title"] == "Recruiting Scheduler"
    closed = conn.execute(
        "SELECT external_id FROM postings WHERE closed_at IS NOT NULL ORDER BY external_id"
    ).fetchall()
    assert [row["external_id"] for row in closed] == [
        "8112448",  # Fraud Strategist
        "8181034",  # Manager, Customer Success Manager
        "8189020",  # India Tax Lead - Tax, APAC
        "8225567",  # Specialist Solutions Architect, Fraud & Risk (Asia-Pacific)
        "8438352",  # People Operations Specialist, Offboarding
    ]


def test_i2_new_closed_and_reposted_together(conn, boards):
    """The real day had no repost, so this is t0 with three edits:

    Stripe    8138044 "Account Executive, AI Sales" is republished as 90000001
    Palantir  6ed76ce8… "Administrative Business Partner" is taken down
    Ramp      a new job, ramp-new, is added
    """
    run(conn, boards, T0)
    t1 = copy.deepcopy(boards)
    republished = next(job for job in t1["greenhouse"]["jobs"] if job["id"] == 8138044)
    republished["id"] = 90000001
    taken_down = "6ed76ce8-4156-4b60-b120-403538bd66cd"
    t1["lever"] = [job for job in t1["lever"] if job["id"] != taken_down]
    added = t1["ashby"]["jobs"][0] | {"id": "ramp-new", "title": "Data Analyst, New Grad"}
    t1["ashby"]["jobs"].append(added)

    first, second, third = (run(conn, t1, T0 + HOUR * n) for n in (1, 2, 3))
    assert (first.new, first.reposted, first.closed) == (2, 1, 0)
    assert (second.new, second.reposted, second.closed) == (0, 0, 0)
    assert (third.new, third.reposted, third.closed) == (0, 0, 2)

    new = conn.execute(
        "SELECT external_id, repost_of IS NOT NULL AS repost FROM postings"
        " WHERE first_seen_at > %s ORDER BY external_id",
        [T0],
    ).fetchall()
    assert [tuple(row.values()) for row in new] == [("90000001", True), ("ramp-new", False)]
    closed = conn.execute(
        "SELECT external_id FROM postings WHERE closed_at IS NOT NULL ORDER BY external_id"
    ).fetchall()
    assert [row["external_id"] for row in closed] == [taken_down, "8138044"]
    assert posting(conn, "90000001")["repost_of"] == posting(conn, "8138044")["id"]
    assert posting(conn, "90000001")["first_seen_at"] == T0 + HOUR


def test_a_job_that_comes_back_keeps_its_first_seen_time(conn, boards):
    run(conn, boards, T0)
    job = boards["ashby"]["jobs"].pop()
    for n in (1, 2, 3):
        run(conn, boards, T0 + HOUR * n)
    assert posting(conn, job["id"])["closed_at"] == T0 + HOUR * 3
    boards["ashby"]["jobs"].append(job)
    back = run(conn, boards, T0 + HOUR * 4)
    row = posting(conn, job["id"])
    assert (back.new, row["closed_at"], row["missed_runs"]) == (0, None, 0)
    assert row["first_seen_at"] == T0


def test_misses_must_be_in_a_row(conn, boards):
    run(conn, boards, T0)
    job = boards["ashby"]["jobs"].pop()
    without = copy.deepcopy(boards)
    boards["ashby"]["jobs"].append(job)
    for n, payload in enumerate([without, without, boards, without, without], start=1):
        assert run(conn, payload, T0 + HOUR * n).closed == 0


@pytest.mark.parametrize("broken", [{"jobs": []}, FetchError("HTTP 503")])
def test_an_empty_or_failed_board_changes_nothing(conn, boards, broken):
    run(conn, boards, T0)
    for n in (1, 2, 3, 4):
        summary = run(conn, boards | {"ashby": broken}, T0 + HOUR * n)
        assert (summary.status, summary.closed, list(summary.failures)) == ("partial", 0, ["Ramp"])
    row = one(conn, "SELECT count(*) AS n FROM postings WHERE missed_runs > 0")
    assert row["n"] == 0


def test_a_company_with_no_jobs_from_the_start_is_not_a_failure(conn):
    summary = run(conn, {"ashby": {"jobs": []}}, T0, [RAMP])
    assert (summary.status, summary.failures) == ("ok", {})


def ashby_job(external_id, published_at, title="Data Analyst"):
    return {
        "id": external_id,
        "title": title,
        "location": "Boston, MA",
        "jobUrl": f"https://jobs.example/{external_id}",
        "publishedAt": published_at.isoformat() if published_at else None,
    }


def test_first_run_only_treats_the_last_48_hours_as_new(conn):
    jobs = [
        ashby_job("recent", T0 - timedelta(hours=47)),
        ashby_job("old", T0 - timedelta(hours=49), "Old"),
        ashby_job("undated", None, "Undated"),
    ]
    assert run(conn, {"ashby": {"jobs": jobs}}, T0, [RAMP]).baseline == 2
    assert posting(conn, "recent")["is_baseline"] is False
    # After the first run, an old publish date no longer matters.
    jobs.append(ashby_job("late", T0 - timedelta(days=9), "Late"))
    assert run(conn, {"ashby": {"jobs": jobs}}, T0 + HOUR, [RAMP]).baseline == 0


def test_two_open_jobs_with_the_same_title_are_not_reposts(conn):
    jobs = [ashby_job("a", T0)]
    run(conn, {"ashby": {"jobs": jobs}}, T0, [RAMP])
    summary = run(conn, {"ashby": {"jobs": [*jobs, ashby_job("b", T0)]}}, T0 + HOUR, [RAMP])
    assert (summary.new, summary.reposted) == (1, 0)


def test_gaps_and_total_failure_are_errors(conn, boards):
    down = FetchError("timeout")
    summary = run(conn, dict.fromkeys(boards, down), T0)
    assert summary.status == "failed"
    run_id, previous = start_run(conn, T0 + HOUR * 4)
    assert previous == T0
    assert ingest.run_errors(summary, previous, T0 + HOUR * 4) == [
        "no board could be read",
        "runs were missed: the previous one started 2026-12-24 00:00 UTC",
    ]
    summary.status = "partial"
    assert ingest.run_errors(summary, previous, T0 + HOUR * 3) == []
    fail_run(conn, run_id)
    assert one(conn, "SELECT status FROM runs WHERE id = %s", run_id)["status"] == "failed"


def test_a_crash_while_saving_leaves_no_partial_run(conn, boards, monkeypatch):
    monkeypatch.setattr("reqwatch.store._count_new", lambda *_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        run(conn, boards, T0)
    assert one(conn, "SELECT count(*) AS n FROM postings")["n"] == 0
