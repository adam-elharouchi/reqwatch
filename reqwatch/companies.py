"""python -m reqwatch.companies verify"""

import argparse
import sys

from reqwatch.config import load_companies, user_agent
from reqwatch.fetch import read_boards
from reqwatch.sources.client import PoliteClient


def verify() -> int:
    """Check that every board answers and every job on it can be read."""
    companies = load_companies()
    failed = 0
    with PoliteClient(user_agent()) as client:
        for result in read_boards(client, companies):
            company = result.company
            failed += result.error is not None
            status = f"FAIL {result.error}" if result.error else f"ok   {len(result.postings)} jobs"
            print(f"{company.name:<24}{company.ats:<12}{status}", flush=True)
    print(f"\n{len(companies) - failed} of {len(companies)} boards ok")
    return 1 if failed or not companies else 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.companies")
    parser.add_argument("command", choices=["verify"])
    parser.parse_args()
    return verify()


if __name__ == "__main__":
    sys.exit(main())
