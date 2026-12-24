"""Classifier accuracy against tests/eval/titles.json. Fails if family OR level is too low."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from reqwatch.classify import FAMILIES, LEVELS, classify
from reqwatch.config import ROOT, eval_threshold

TITLES_FILE = ROOT / "tests" / "eval" / "titles.json"


@dataclass(frozen=True)
class Miss:
    kind: str
    expected: str
    got: str
    title: str


def load_titles(path: Path = TITLES_FILE) -> list[dict[str, str]]:
    titles = json.loads(path.read_text(encoding="utf-8"))
    for entry in titles:
        if entry["family"] not in FAMILIES or entry["level"] not in LEVELS:
            raise ValueError(f"unknown label on {entry['title']!r}")
    return titles


def evaluate(titles: list[dict[str, str]]) -> tuple[dict[str, float], list[Miss]]:
    """Accuracy in percent for each half, and every miss."""
    if not titles:
        raise ValueError("no labeled titles")
    misses = []
    for entry in titles:
        family, level = classify(entry["title"])
        for kind, got in (("family", family), ("level", level)):
            if got != entry[kind]:
                misses.append(Miss(kind, entry[kind], got, entry["title"]))
    wrong = Counter(miss.kind for miss in misses)
    scores = {k: 100 * (1 - wrong[k] / len(titles)) for k in ("family", "level")}
    return scores, misses


def main() -> int:
    titles = load_titles()
    scores, misses = evaluate(titles)
    threshold = eval_threshold()
    causes = Counter((m.kind, m.expected, m.got) for m in misses)
    for (kind, expected, got), count in causes.most_common():
        print(f"\n{kind}: expected {expected}, got {got} ({count})")
        for miss in misses:
            if (miss.kind, miss.expected, miss.got) == (kind, expected, got):
                print(f"  {miss.title}")
    print(f"\n{len(titles)} titles, threshold {threshold:g}%")
    for kind, score in scores.items():
        print(f"{kind:<7}{score:5.1f}%  {'ok' if score >= threshold else 'BELOW THRESHOLD'}")
    return 0 if all(score >= threshold for score in scores.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
