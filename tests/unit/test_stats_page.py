import re
from datetime import UTC, datetime, timedelta

import pytest

from reqwatch.page import BOARD_ROWS, _place, duration, render, write_site
from reqwatch.stats import Arrival, Board, Stats

NOW = datetime(2026, 12, 28, 14, 33, tzinfo=UTC)
EMPTY = Board([], frozenset())
STATS = Stats(70, 1, 1, 1, None, None, None, None, 0, None)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "None yet"),
        (timedelta(0), "0 min"),
        (timedelta(minutes=47), "47 min"),
        (timedelta(hours=3), "3 h"),
        (timedelta(hours=3, minutes=10), "3 h 10 min"),
        (timedelta(hours=52), "2 d 4 h"),
    ],
)
def test_duration(value, expected):
    assert duration(value) == expected


def test_every_file_the_page_uses_is_in_the_site(tmp_path):
    write_site(STATS, EMPTY, ["Example Co"], tmp_path)
    page = (tmp_path / "index.html").read_text()
    css = (tmp_path / "tokens.css").read_text()
    loaded = re.findall(r'<(?:link|script|img)[^>]*(?:href|src)="([^"]+)"', page)
    names = sorted(link.split("?v=")[0] for link in loaded)
    assert names == ["base.css", "flaps.js", "site.css", "site.js", "tokens.css"]
    assert all((tmp_path / name).exists() for name in names)
    # Browsers keep files for 10 minutes; a new address means a new page never gets old styles.
    assert all(re.search(r"\?v=[0-9a-f]{8}$", link) for link in loaded)
    assert "https://" not in css and "$" not in page  # no outside requests, nothing left unfilled
    for font in ("b612", "b612-mono"):
        assert f"{font}-latin-400-normal.woff2" in css
        assert (tmp_path / f"{font}-latin-400-normal.woff2").stat().st_size > 5000


def arrival(**changes):
    values = dict(company="Example Co", title="Analyst", place="Boston, MA", first_seen_at=NOW)
    return Arrival(**(values | {"url": "https://example.com/1"} | changes))


def test_job_text_is_escaped_and_unsafe_rows_are_left_out():
    board = Board(
        [
            arrival(title='<script>alert("x")</script>'),
            arrival(title="Unsafe link", url="javascript:alert(1)"),
            arrival(title="\u30c7\u30ea\u30d0\u30ea\u30fc"),  # wider than one flap
        ],
        frozenset({"Example Co"}),
    )
    page = render(STATS, board, ["Example Co"])
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert "javascript:" not in page and "\u30c7" not in page
    assert '<li class="new">Example Co</li>' in page and ">09:33<" in page


def test_board_is_full_but_no_longer():
    board = Board([arrival(company=f"C{n}") for n in range(20)], frozenset())
    assert render(STATS, board, []).count("spotted 09:33 Eastern") == BOARD_ROWS


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Remote, Remote, United States", "Remote"),
        ("New York, NY | San Francisco, CA", "New York, NY"),
        ("United States", "United States"),
        ("Dublin, IE; London, UK", "Dublin, IE"),
    ],
)
def test_place_is_the_first_one_without_repeats(raw, expected):
    assert _place(raw) == expected
