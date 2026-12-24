from datetime import UTC, datetime, timedelta

import pytest

from reqwatch.dedupe import Gone, find_reposts
from reqwatch.normalize import normalize

NOW = datetime(2026, 12, 24, tzinfo=UTC)


def posting(title="Data Analyst", location="Boston, MA"):
    raw = {"id": "new", "title": title, "location": location, "jobUrl": "https://x.example/1"}
    return normalize("ashby", "a", raw)


def gone(id=1, closed_days=None, seen_hours=1, title="data analyst", location="boston ma"):
    closed = None if closed_days is None else NOW - timedelta(days=closed_days)
    return Gone(id, title, location, NOW - timedelta(hours=seen_hours), closed)


@pytest.mark.parametrize(
    ("old", "expected"),
    [
        (gone(), {"new": 1}),  # missing, not closed yet
        (gone(closed_days=30), {"new": 1}),
        (gone(closed_days=31), {}),
        (gone(title="data engineer"), {}),
        (gone(location="new york ny"), {}),
    ],
)
def test_rule(old, expected):
    assert find_reposts([posting()], [old], NOW) == expected


def test_punctuation_and_case_do_not_matter():
    assert find_reposts([posting("DATA ANALYST -", " boston ma")], [gone()], NOW) == {"new": 1}


def test_the_most_recently_seen_match_wins():
    assert find_reposts([posting()], [gone(1, seen_hours=9), gone(2, seen_hours=2)], NOW) == {
        "new": 2
    }
