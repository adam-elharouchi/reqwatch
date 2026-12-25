"""I3, I4 and the daily cap from DESIGN.md §9, against a stand-in for Resend."""

from datetime import UTC, datetime, timedelta

import pytest

from reqwatch.config import Company
from reqwatch.digest.deliver import preview
from reqwatch.digest.send import KeyUsedError, SendError, deliver
from reqwatch.fetch import BoardResult
from reqwatch.match import Filters
from reqwatch.normalize import normalize
from reqwatch.store import save_run, start_run
from reqwatch.subscribers import Subscriber, sync_subscribers, unsubscribe

RAMP = Company("Ramp", "ashby", "ramp")
READER = "reader@example.com"
# 09:40 and 16:40 Eastern
MORNING = datetime(2026, 12, 28, 14, 40, tzinfo=UTC)
AFTERNOON = datetime(2026, 12, 28, 21, 40, tzinfo=UTC)


class FakeResend:
    """Delivers each idempotency key once, like Resend."""

    def __init__(self):
        self.inbox = []
        self.requests = []
        self.accepted = {}
        self.fail_with = None  # raised instead of accepting
        self.crash_after = None  # raised after accepting

    def send(self, email):
        self.requests.append(email)
        if self.fail_with:
            raise self.fail_with
        if email.idempotency_key not in self.accepted:
            self.accepted[email.idempotency_key] = email
            self.inbox.append(email)
        elif self.accepted[email.idempotency_key] != email:
            raise KeyUsedError("used")
        if self.crash_after:
            raise self.crash_after


@pytest.fixture(autouse=True)
def hash_key(monkeypatch):
    monkeypatch.setenv("EMAIL_HASH_KEY", "k" * 32)


@pytest.fixture
def resend():
    return FakeResend()


def subscribe(conn, email=READER, confirmed_at=MORNING - timedelta(days=1)):
    filters = Filters(
        frozenset({"DATA_ANALYTICS"}), frozenset({"NEW_GRAD"}), frozenset({"BOSTON", "NYC"})
    )
    sync_subscribers(conn, [Subscriber(email, confirmed_at, filters)])


def ingest(conn, now, *titles, age=timedelta(0)):
    jobs = [
        {
            "id": title,
            "title": title,
            "location": "Boston, MA",
            "jobUrl": "https://jobs.example/1",
            "publishedAt": (now - age).isoformat(),
        }
        for title in titles
    ]
    run_id, _ = start_run(conn, now)
    result = BoardResult(RAMP, [normalize("ashby", "ramp", job) for job in jobs])
    return save_run(conn, run_id, now, [result])


def send(conn, resend, now, cap=90):
    return deliver(conn, resend, "admin@example.com", cap, clock=lambda: now)


def statuses(conn):
    return [row["status"] for row in conn.execute("SELECT status FROM sends ORDER BY id")]


def test_a_match_is_sent_once(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad", "Data Analyst", "Senior Data Analyst")
    assert send(conn, resend, MORNING).sent == 1
    assert send(conn, resend, MORNING + timedelta(hours=1)).sent == 0
    [email] = resend.inbox
    assert email.to == READER
    assert email.subject == "1 NEW POSTING · DATA & ANALYTICS · DEC 28, 09:30"
    assert "Senior" not in email.text


def test_i1_an_unchanged_board_sends_no_second_email(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    send(conn, resend, MORNING)
    ingest(conn, AFTERNOON, "Data Analyst, New Grad")
    result = send(conn, resend, AFTERNOON)
    assert (result.sent, result.empty, len(resend.inbox)) == (0, 1, 1)
    assert statuses(conn) == ["sent", "empty"]


def test_a_match_found_between_digests_waits_for_the_next_one(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Chef")
    assert send(conn, resend, MORNING).empty == 1
    later = MORNING + timedelta(hours=2)
    ingest(conn, later, "Chef", "Data Analyst, New Grad")
    assert send(conn, resend, later).sent == 0
    assert send(conn, resend, AFTERNOON).sent == 1


def test_i3_crash_after_resend_accepts_delivers_once(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.crash_after = KeyboardInterrupt()  # the process dies before the row is updated
    with pytest.raises(KeyboardInterrupt):
        send(conn, resend, MORNING)
    assert statuses(conn) == ["pending"]

    resend.crash_after = None
    next_run = MORNING + timedelta(hours=1)
    ingest(conn, next_run, "Data Analyst, New Grad", "Analytics Associate")
    assert send(conn, resend, next_run).sent == 1
    assert len(resend.inbox) == 1
    assert resend.requests[0] == resend.requests[1]
    assert statuses(conn) == ["sent"]


def test_i3_pending_is_dropped_after_24_hours(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.fail_with = SendError("HTTP 500")
    assert send(conn, resend, MORNING).failed == 1
    assert send(conn, resend, MORNING + timedelta(hours=23)).failed == 1
    resend.fail_with = None
    result = send(conn, resend, MORNING + timedelta(hours=24))
    assert result.dropped == 1 and resend.inbox == []
    assert statuses(conn)[0] == "dropped"


def test_a_key_used_for_another_email_is_not_retried(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.fail_with = KeyUsedError("used")
    assert send(conn, resend, MORNING).dropped == 1
    assert statuses(conn) == ["dropped"]


def test_i4_unconfirmed_gets_nothing(conn, resend):
    subscribe(conn, confirmed_at=None)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    send(conn, resend, MORNING)
    assert resend.requests == [] and statuses(conn) == []


def test_i4_unsubscribed_gets_nothing_and_cannot_be_added_back(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.fail_with = SendError("HTTP 500")
    send(conn, resend, MORNING)
    resend.fail_with = None
    resend.requests.clear()

    assert unsubscribe(conn, " Reader@Example.com ")
    subscribe(conn)
    ingest(conn, AFTERNOON, "Data Analyst, New Grad", "Analytics Associate")
    send(conn, resend, MORNING + timedelta(hours=1))
    send(conn, resend, AFTERNOON)
    assert resend.requests == []
    rows = conn.execute("SELECT email, unsubscribed_at FROM subscribers").fetchall()
    assert len(rows) == 1 and rows[0]["email"] is None and rows[0]["unsubscribed_at"]


def test_i4_removed_from_the_file_gets_nothing(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.fail_with = SendError("HTTP 500")
    send(conn, resend, MORNING)  # leaves a pending email
    resend.fail_with = None
    resend.requests.clear()
    sync_subscribers(conn, [])
    assert send(conn, resend, MORNING + timedelta(hours=1)).dropped == 1
    assert resend.requests == []


def test_daily_cap_stops_sending_and_says_so(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    assert send(conn, resend, MORNING, cap=1).sent == 1
    ingest(conn, AFTERNOON, "Data Analyst, New Grad", "Analytics Associate")
    result = send(conn, resend, AFTERNOON, cap=1)
    assert (result.sent, result.over_cap, len(resend.requests)) == (0, 1, 1)
    assert "daily cap of 1 reached" in result.log[0]
    # Yesterday's email no longer counts, so the waiting one goes out.
    assert send(conn, resend, MORNING + timedelta(hours=24), cap=1).sent == 1


def test_jobs_already_old_on_the_first_run_are_never_sent(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad", age=timedelta(days=3))
    assert send(conn, resend, MORNING).empty == 1
    ingest(conn, AFTERNOON, "Data Analyst, New Grad", age=timedelta(days=3))
    assert send(conn, resend, AFTERNOON).empty == 1
    assert resend.requests == []


def test_closed_jobs_are_left_out(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING - timedelta(hours=5), "Data Analyst, New Grad")
    for hours in (4, 3, 2):
        ingest(conn, MORNING - timedelta(hours=hours), "Chef")
    assert send(conn, resend, MORNING).empty == 1


def test_preview_needs_no_settings_and_changes_nothing(conn, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "")
    monkeypatch.setenv("EMAIL_HASH_KEY", "")
    ingest(conn, MORNING, "Data Analyst, New Grad")
    digest = preview(conn, MORNING)
    assert digest.subject == "1 NEW POSTING · DATA & ANALYTICS · DEC 28, 09:30"
    assert statuses(conn) == []
    assert preview(conn, MORNING + timedelta(hours=49)) is None


def test_logs_never_contain_the_address(conn, resend):
    subscribe(conn)
    ingest(conn, MORNING, "Data Analyst, New Grad")
    resend.fail_with = SendError("HTTP 500")
    log = send(conn, resend, MORNING).log
    resend.fail_with = None
    log += send(conn, resend, MORNING).log
    assert len(log) == 2 and not any("@" in line for line in log)
