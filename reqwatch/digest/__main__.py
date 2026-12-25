"""python -m reqwatch.digest (--preview | --to-self)

--preview  write the last 48 hours as a digest to preview/, without sending it
--to-self  send the due digest now, without a new ingest
"""

import argparse
import sys
from datetime import UTC, datetime

from reqwatch.config import ROOT
from reqwatch.db import connect
from reqwatch.digest.deliver import SetupError, deliver_due, preview

PREVIEW_DIR = ROOT / "preview"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.digest")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true", help="write it to preview/, send nothing")
    mode.add_argument("--to-self", action="store_true", help="send the due digest now")
    args = parser.parse_args()
    return _preview() if args.preview else _send()


def _preview() -> int:
    with connect() as conn:
        digest = preview(conn, datetime.now(UTC))
    if digest is None:
        print("Nothing new matched in the last 48 hours, so there would be no email.")
        return 0
    PREVIEW_DIR.mkdir(exist_ok=True)
    (PREVIEW_DIR / "digest.html").write_text(digest.html, encoding="utf-8")
    (PREVIEW_DIR / "digest.txt").write_text(digest.text, encoding="utf-8")
    print(f"Subject: {digest.subject}\n\n{digest.text}\nwrote preview/digest.html")
    return 0


def _send() -> int:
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
