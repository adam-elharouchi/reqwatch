"""python -m reqwatch.ingest --once [--dry-run | --no-email]"""

import argparse
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta

from reqwatch.classify import FAMILIES
from reqwatch.config import load_companies, user_agent
from reqwatch.db import connect
from reqwatch.digest.deliver import SetupError, deliver_due
from reqwatch.fetch import BoardResult, read_boards
from reqwatch.locations import UNKNOWN
from reqwatch.sources.client import PoliteClient
from reqwatch.store import RunSummary, fail_run, save_run, start_run

MAX_GAP = timedelta(hours=3)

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


def ingest_once(*, email: bool = True) -> int:
    """One hourly run: read every board, save, then send any digest that is due."""
    now = datetime.now(UTC)
    with connect() as conn:
        run_id, previous = start_run(conn, now)
    try:
        with PoliteClient(user_agent()) as client:
            results = list(read_boards(client, load_companies()))
        # A new connection: a hosted database may drop one left idle during the fetch.
        with connect() as conn:
            summary = save_run(conn, run_id, now, results)
    except BaseException:
        with connect() as conn:
            fail_run(conn, run_id)
        raise
    print(report(results))
    print(
        f"\nrun {summary.run_id} {summary.status}: {summary.new} new"
        f" ({summary.baseline} already old, {summary.reposted} reposted), {summary.closed} closed"
    )

    problems = [f"{name}: {reason}" for name, reason in summary.failures.items()]
    print("".join(f"board failed, nothing changed for it: {line}\n" for line in problems), end="")
    errors = run_errors(summary, previous, now)
    if email:
        errors += _send_due()
    for error in errors:
        print(f"ERROR: {error}")
    return 1 if errors else 0


def run_errors(summary: RunSummary, previous: datetime | None, now: datetime) -> list[str]:
    """Reasons to turn the scheduled job red even though the run finished."""
    errors = []
    if summary.status == "failed":
        errors.append("no board could be read")
    if previous is not None and now - previous > MAX_GAP:
        errors.append(f"runs were missed: the previous one started {previous:%Y-%m-%d %H:%M} UTC")
    return errors


def _send_due() -> list[str]:
    try:
        with connect() as conn:
            delivery = deliver_due(conn)
    except (SetupError, ValueError) as exc:
        return [str(exc)]
    if delivery is None:
        print("email: nobody has confirmed, nothing sent")
        return []
    print("".join(f"email: {line}\n" for line in delivery.log), end="")
    return [f"{delivery.failed} emails failed"] if delivery.failed else []


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.ingest")
    parser.add_argument("--once", action="store_true", required=True, help="run one ingest")
    parser.add_argument("--dry-run", action="store_true", help="read the boards, save nothing")
    parser.add_argument("--no-email", action="store_true", help="save the jobs, send nothing")
    args = parser.parse_args()
    if not args.dry_run:
        return ingest_once(email=not args.no_email)
    with PoliteClient(user_agent()) as client:
        results = list(read_boards(client, load_companies()))
    print(report(results))
    return 0 if any(result.error is None for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
