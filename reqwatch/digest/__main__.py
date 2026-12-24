"""python -m reqwatch.digest --to-self: send the due digest now, without a new ingest."""

import argparse
import sys

from reqwatch.db import connect
from reqwatch.digest.deliver import SetupError, deliver_due


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.digest")
    parser.add_argument("--to-self", action="store_true", required=True)
    parser.parse_args()
    with connect() as conn:
        try:
            delivery = deliver_due(conn)
        except (SetupError, ValueError) as exc:
            print(f"ERROR: {exc}")
            return 1
    if delivery is None:
        print("Nobody has confirmed. Fill in confirmed_at in config/subscribers.yaml.")
        return 1
    print("\n".join(delivery.log) or "The latest digest was already handled.")
    return 1 if delivery.failed else 0


if __name__ == "__main__":
    sys.exit(main())
