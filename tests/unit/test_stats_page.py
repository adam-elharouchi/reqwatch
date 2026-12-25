from datetime import timedelta

import pytest

from reqwatch.stats import Stats, duration, write_site


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "NONE YET"),
        (timedelta(0), "0 MIN"),
        (timedelta(minutes=47), "47 MIN"),
        (timedelta(hours=3), "3 H"),
        (timedelta(hours=3, minutes=10), "3 H 10 MIN"),
        (timedelta(hours=52), "2 D 4 H"),
    ],
)
def test_duration(value, expected):
    assert duration(value) == expected


def test_every_file_the_page_uses_is_in_the_site(tmp_path):
    write_site(Stats(70, 1, 1, 1, None, None, None, None, 0), tmp_path)
    page = (tmp_path / "index.html").read_text()
    css = (tmp_path / "tokens.css").read_text()
    assert "https://" not in page + css  # no outside requests
    for name in ("tokens.css", "stats.css"):
        assert f'href="{name}"' in page and (tmp_path / name).exists()
    for font in ("source-serif-4", "ibm-plex-mono"):
        assert f"{font}-latin-400-normal.woff2" in css
        assert (tmp_path / f"{font}-latin-400-normal.woff2").stat().st_size > 5000
