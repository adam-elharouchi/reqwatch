"""Save one real response per job board as a fixture.

    python tests/fixtures/capture.py t1

Job descriptions are removed: nothing reads them, and they are the companies' own text.
"""

import json
import sys
from pathlib import Path
from typing import Any

from reqwatch.config import Company, user_agent
from reqwatch.sources import SOURCES
from reqwatch.sources.client import PoliteClient

BOARDS = Path(__file__).parent / "boards"
COMPANIES = (
    Company("Stripe", "greenhouse", "stripe"),
    Company("Palantir", "lever", "palantir"),
    Company("Ramp", "ashby", "ramp"),
)
PREFIXES = ("description", "additional", "opening", "lists")


def strip_text(payload: Any) -> Any:
    for job in payload if isinstance(payload, list) else payload["jobs"]:
        for key in [k for k in job if k.startswith(PREFIXES)]:
            del job[key]
    return payload


def save(ats: str, snapshot: str, payload: Any) -> Path:
    path = BOARDS / f"{ats}-{snapshot}.json"
    text = json.dumps(strip_text(payload), ensure_ascii=False, indent=1)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: capture.py SNAPSHOT   (for example: t1)")
    with PoliteClient(user_agent()) as client:
        for company in COMPANIES:
            payload = client.get_json(SOURCES[company.ats].url(company))
            print(save(company.ats, sys.argv[1], payload))


if __name__ == "__main__":
    main()
