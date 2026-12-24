"""python -m reqwatch.ingest --once --dry-run"""

import argparse
import sys
from collections import Counter

from reqwatch.classify import FAMILIES
from reqwatch.config import load_companies, user_agent
from reqwatch.fetch import BoardResult, read_boards
from reqwatch.locations import UNKNOWN
from reqwatch.sources.client import PoliteClient

_SHORT = {"DATA_ANALYTICS": "data", "STRATEGY_OPS": "strat", "FINANCE": "fin", "PRODUCT": "prod"}
_SHOWN = [family for family in FAMILIES if family in _SHORT]


def report(results: list[BoardResult]) -> str:
    """Per-company counts, failures, and every location text that maps to no bucket."""
    columns = "".join(f"{_SHORT[family]:>7}" for family in _SHOWN)
    lines = [f"{'company':<24}{'jobs':>7}{columns}{'no loc':>8}"]
    totals: Counter[str] = Counter()
    unmapped: Counter[str] = Counter()
    for result in results:
        if result.error:
            lines.append(f"{result.company.name:<24} FAILED: {result.error}")
            continue
        counts = Counter(posting.family for posting in result.postings)
        lost = [p.location_raw for p in result.postings if p.location_buckets == (UNKNOWN,)]
        counts["jobs"], counts["lost"] = len(result.postings), len(lost)
        totals.update(counts)
        unmapped.update(lost)
        lines.append(_row(result.company.name, counts))
    lines.append(_row("TOTAL", totals))
    failed = sum(result.error is not None for result in results)
    lines.append(f"\n{len(results) - failed} of {len(results)} boards read")
    if unmapped:
        lines.append("\nLocations with no bucket (these jobs reach nobody):")
        lines += [f"{count:>6}  {raw or '(empty)'}" for raw, count in unmapped.most_common()]
    return "\n".join(lines)


def _row(name: str, counts: Counter[str]) -> str:
    families = "".join(f"{counts[family]:>7}" for family in _SHOWN)
    return f"{name:<24}{counts['jobs']:>7}{families}{counts['lost']:>8}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.ingest")
    parser.add_argument("--once", action="store_true", required=True, help="run one ingest")
    parser.add_argument("--dry-run", action="store_true", help="read the boards, save nothing")
    args = parser.parse_args()
    if not args.dry_run:
        parser.error("saving to the database is not built yet; add --dry-run")
    with PoliteClient(user_agent()) as client:
        results = list(read_boards(client, load_companies()))
    print(report(results))
    return 0 if any(result.error is None for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
