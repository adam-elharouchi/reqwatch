import pytest

from reqwatch import eval as evaluation


def entry(title, family, level):
    return {"title": title, "family": family, "level": level}


def test_family_and_level_are_scored_separately():
    titles = [
        entry("Data Analyst", "DATA_ANALYTICS", "MID"),
        entry("Data Analyst", "FINANCE", "MID"),
        entry("Data Analyst", "FINANCE", "MID"),
        entry("Data Analyst", "DATA_ANALYTICS", "SENIOR"),
    ]
    scores, misses = evaluation.evaluate(titles)
    assert scores == {"family": 50, "level": 75}
    assert len(misses) == 3


@pytest.mark.parametrize(("family", "level"), [("FINANCE", "MID"), ("DATA_ANALYTICS", "SENIOR")])
def test_fails_when_either_half_is_below_the_threshold(monkeypatch, family, level):
    monkeypatch.setattr(evaluation, "load_titles", lambda: [entry("Data Analyst", family, level)])
    assert evaluation.main() == 1


def test_there_are_100_labeled_titles():
    assert len(evaluation.load_titles()) == 100
