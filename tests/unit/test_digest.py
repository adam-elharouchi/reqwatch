import json
from datetime import UTC, date, datetime, time, timedelta

import httpx
import pytest

from reqwatch.digest import render
from reqwatch.digest.build import ago, build_digest, short_location
from reqwatch.digest.send import Email, KeyUsedError, ResendSender, SendError
from reqwatch.digest.slots import Slot, latest_slot
from reqwatch.match import Filters, Listing, choose

NOW = datetime(2026, 12, 28, 14, 40, tzinfo=UTC)
SLOT = Slot(date(2026, 12, 28), time(9, 30))


def listing(number=1, **changes):
    values = {
        "id": number,
        "company": "Example Co",
        "ats": "greenhouse",
        "title": "Data Analyst, New Grad",
        "url": f"https://example.com/jobs/{number}",
        "location_raw": "Boston, MA",
        "location_buckets": ("BOSTON",),
        "family": "DATA_ANALYTICS",
        "level": "NEW_GRAD",
        "published_at": NOW - timedelta(hours=2),
        "first_seen_at": NOW - timedelta(minutes=47),
        "is_repost": False,
    }
    return Listing(**(values | changes))


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        ("2026-12-28T14:29:59+00:00", Slot(date(2026, 12, 27), time(16, 30))),
        ("2026-12-28T14:30:00+00:00", SLOT),
        ("2026-12-28T21:30:00+00:00", Slot(date(2026, 12, 28), time(16, 30))),
        ("2026-12-29T04:00:00+00:00", Slot(date(2026, 12, 28), time(16, 30))),
        # Summer time: 09:30 Eastern is 13:30 UTC
        ("2027-07-01T13:30:00+00:00", Slot(date(2027, 7, 1), time(9, 30))),
    ],
)
def test_latest_slot(now, expected):
    assert latest_slot(datetime.fromisoformat(now)) == expected


FILTERS = Filters(frozenset({"DATA_ANALYTICS"}), frozenset({"NEW_GRAD"}), frozenset({"BOSTON"}))


def test_all_three_filters_must_match():
    wrong = [{"family": "FINANCE"}, {"level": "MID"}, {"location_buckets": ("NYC",)}]
    assert choose(FILTERS, [listing(1), *(listing(2, **change) for change in wrong)]) == [
        listing(1)
    ]
    assert choose(FILTERS, [listing(1, location_buckets=("NYC", "BOSTON"))])


def test_only_the_25_newest_are_kept():
    many = [listing(n, first_seen_at=NOW - timedelta(hours=n)) for n in range(1, 31)]
    assert [x.id for x in choose(FILTERS, reversed(many))] == list(range(1, 26))


def test_wording_matches_the_design():
    digest = build_digest(
        [
            listing(1),
            listing(
                2,
                company="Sample Inc",
                ats="ashby",
                title="Analytics Associate",
                location_raw="Remote - US",
                first_seen_at=NOW - timedelta(hours=3),
                published_at=datetime(2026, 12, 21, 15, tzinfo=UTC),
                is_repost=True,
            ),
        ],
        SLOT,
        NOW,
        "admin@example.com",
    )
    assert digest.subject == "2 new jobs: Example Co and Sample Inc"
    assert digest.text == (
        """\
2 new jobs landed
Reqwatch, Monday, December 28, 09:30 ET


Example Co
Data Analyst, New Grad
Boston, MA
Spotted 47 min ago, at 08:53 ET
Data & analytics, new grad. Via Greenhouse.
https://example.com/jobs/1


Sample Inc
Analytics Associate (repost)
Remote - US
Spotted 3 h ago, at 06:40 ET
Data & analytics, new grad. Published Dec 21. Via Ashby.
https://example.com/jobs/2


You get this because you signed up for Reqwatch.
Unsubscribe: mailto:admin@example.com?subject=UNSUBSCRIBE
"""
    )


@pytest.mark.parametrize(
    ("companies", "expected"),
    [
        ("A", "1 new job: A"),
        ("ABC", "3 new jobs: A, B and C"),
        ("ABCDE", "5 new jobs: A, B, C and 2 more"),
        ("AAB", "3 new jobs: A and B"),
    ],
)
def test_subject_names_the_companies(companies, expected):
    jobs = [listing(n, company=name) for n, name in enumerate(companies)]
    assert build_digest(jobs, SLOT, NOW, "a@b.c").subject == expected


def test_html_loads_nothing_from_outside():
    html = build_digest([listing()], SLOT, NOW, "a@b.c").html
    assert not any(tag in html for tag in ("<img", "<script", "<link", "url(", "@import"))


def test_an_empty_digest_does_not_exist():
    assert build_digest([], SLOT, NOW, "admin@example.com") is None


def test_job_text_is_escaped_in_html():
    digest = build_digest(
        [listing(title="<script>x</script>", url='https://e.com/?a=1&b="2')], SLOT, NOW, "a@b.c"
    )
    assert "<script>" not in digest.html
    assert 'href="https://e.com/?a=1&amp;b=&quot;2"' in digest.html


def test_postings_older_than_a_day_are_marked_stale():
    old = build_digest([listing(first_seen_at=NOW - timedelta(days=2))], SLOT, NOW, "a@b.c")
    fresh = build_digest([listing()], SLOT, NOW, "a@b.c")
    assert "Spotted 2 days ago" in old.text
    dimmed = f"color:{render.MUTED};font-family"
    assert dimmed in old.html and dimmed not in fresh.html


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (timedelta(seconds=5), "1 min ago"),
        (timedelta(minutes=59), "59 min ago"),
        (timedelta(minutes=60), "1 h ago"),
        (timedelta(hours=23, minutes=59), "23 h ago"),
        (timedelta(hours=24), "1 day ago"),
    ],
)
def test_ago(age, expected):
    assert ago(age) == expected


def test_long_location_lists_are_shortened():
    assert short_location("A | B; C") == "A; B; C"
    assert short_location("A | B | A | C | D | E") == "A; B; C +2 more"


EMAIL = Email("reader@example.com", "s", "<p>h</p>", "t", "admin@example.com", "key-1")


def test_resend_request():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"id": "1"})

    ResendSender("secret", transport=httpx.MockTransport(handler)).send(EMAIL)
    [request] = seen
    assert str(request.url) == "https://api.resend.com/emails"
    assert request.headers["authorization"] == "Bearer secret"
    assert request.headers["idempotency-key"] == "key-1"
    assert json.loads(request.content) == {
        "from": "Reqwatch <onboarding@resend.dev>",
        "to": ["reader@example.com"],
        "subject": "s",
        "html": "<p>h</p>",
        "text": "t",
        "headers": {"List-Unsubscribe": "<mailto:admin@example.com?subject=UNSUBSCRIBE>"},
    }


@pytest.mark.parametrize(
    ("status", "name", "error"),
    [
        (500, "application_error", SendError),
        (409, "concurrent_idempotent_requests", SendError),
        (409, "invalid_idempotent_request", KeyUsedError),
    ],
)
def test_resend_errors_never_repeat_the_message(status, name, error):
    body = {"name": name, "message": "about reader@example.com"}
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=body))
    with pytest.raises(SendError) as caught:
        ResendSender("secret", transport=transport).send(EMAIL)
    assert type(caught.value) is error and "@" not in str(caught.value)
