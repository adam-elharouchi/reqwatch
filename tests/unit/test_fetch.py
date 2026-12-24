from datetime import UTC, datetime

import pytest

from reqwatch.config import Company
from reqwatch.fetch import read_board, read_boards
from reqwatch.ingest import report
from reqwatch.normalize import NormalizeError, normalize, normalize_title
from reqwatch.sources import SOURCES, FetchError

GOOD = {"id": "1", "title": "Data Analyst", "jobUrl": "https://x.example/1", "location": "Atlantis"}
BOARD = Company("Good", "ashby", "good")


class FakeClient:
    def __init__(self, responses):
        self.responses = responses

    def get_json(self, url):
        response = self.responses[url.rsplit("/", 1)[-1]]
        if isinstance(response, Exception):
            raise response
        return response


def test_one_failed_board_does_not_stop_the_others():
    client = FakeClient({"bad": FetchError("HTTP 404"), "good": {"jobs": [GOOD]}})
    bad, good = read_boards(client, [Company("Bad", "ashby", "bad"), BOARD])
    assert bad.error == "HTTP 404"
    assert good.error is None and len(good.postings) == 1
    text = report([bad, good])
    assert "FAILED: HTTP 404" in text and "1 of 2 boards read" in text
    assert "1  Atlantis" in text


@pytest.mark.parametrize("payload", [[], {}, {"jobs": None}, {"jobs": ["x"]}, "oops"])
def test_an_unexpected_shape_is_a_failure_not_an_empty_board(payload):
    assert read_board(FakeClient({"good": payload}), BOARD).error == "unexpected response shape"


@pytest.mark.parametrize(
    "broken",
    [{"id": None}, {"title": " "}, {"jobUrl": "/jobs/1"}, {"publishedAt": "2026-12-01T00:00:00"}],
)
def test_one_unreadable_job_fails_the_board(broken):
    result = read_board(FakeClient({"good": {"jobs": [GOOD, GOOD | broken]}}), BOARD)
    assert result.error and result.postings == []


def test_lever_eu_uses_the_eu_host():
    company = Company("A", "lever", "a", region="eu")
    assert SOURCES["lever"].url(company).startswith("https://api.eu.lever.co/")


def test_timestamps_become_utc():
    raw = GOOD | {"publishedAt": "2026-12-01T20:00:00-05:00"}
    assert normalize("ashby", "a", raw).published_at == datetime(2026, 12, 2, 1, tzinfo=UTC)
    assert normalize("ashby", "a", GOOD).published_at is None


def test_greenhouse_cities_come_from_the_custom_field_when_there_is_one():
    raw = {
        "id": 1,
        "title": "Data Analyst",
        "absolute_url": "https://x.example/1",
        "location": {"name": "Hybrid"},
    }
    cities = [{"name": "Cost Center", "value": "1"}]
    assert normalize("greenhouse", "a", raw | {"metadata": cities}).location_raw == "Hybrid"
    cities.append({"name": "Job Posting Location", "value": ["Austin, TX", "New York, NY"]})
    posting = normalize("greenhouse", "a", raw | {"metadata": cities})
    assert posting.location_raw == "Austin, TX (Hybrid) | New York, NY (Hybrid)"
    assert set(posting.location_buckets) == {"OTHER_US", "NYC"}


def test_title_punctuation_is_ignored():
    assert normalize_title("Analyst, Strategy & Ops") == normalize_title("Analyst – Strategy, Ops")


def test_missing_id_is_named_in_the_error():
    with pytest.raises(NormalizeError, match="missing id"):
        normalize("greenhouse", "a", {"title": "x"})
