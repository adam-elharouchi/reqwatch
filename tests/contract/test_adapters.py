"""Each adapter against a real saved response. No network."""

import json
from datetime import UTC, timedelta
from pathlib import Path
from urllib.parse import urlparse

import pytest

from reqwatch.classify import FAMILIES, LEVELS
from reqwatch.config import Company
from reqwatch.fetch import read_board
from reqwatch.locations import BUCKETS

BOARDS = Path(__file__).parent.parent / "fixtures" / "boards"


class SavedResponse:
    def __init__(self, path: Path) -> None:
        self.path = path

    def get_json(self, url: str):
        return json.loads(self.path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("ats", "token", "count", "known"),
    [
        ("greenhouse", "stripe", 726, ("8138044", "Account Executive, AI Sales")),
        (
            "lever",
            "palantir",
            315,
            ("6ed76ce8-4156-4b60-b120-403538bd66cd", "Administrative Business Partner"),
        ),
        (
            "ashby",
            "ramp",
            178,
            ("a6f959cb-1076-40d5-bfd1-7293cc77826b", "Paid Growth Lead, International"),
        ),
    ],
)
def test_adapter_contract(ats, token, count, known):
    result = read_board(SavedResponse(BOARDS / f"{ats}-t0.json"), Company(token, ats, token))
    assert result.error is None
    assert len(result.postings) == count
    assert len({p.external_id for p in result.postings}) == count
    assert {p.external_id: p.title for p in result.postings}[known[0]] == known[1]
    for p in result.postings:
        assert (p.ats, p.company_token) == (ats, token)
        assert p.external_id and p.title and p.title_normalized
        url = urlparse(p.url)
        assert url.scheme == "https" and url.netloc
        assert p.published_at.tzinfo is UTC and p.published_at.utcoffset() == timedelta(0)
        assert p.location_buckets and set(p.location_buckets) <= set(BUCKETS)
        assert p.family in FAMILIES and p.level in LEVELS
