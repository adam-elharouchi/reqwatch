"""Who gets the digest (DESIGN.md §6.2, ADR-0005, ADR-0006).

config/subscribers.yaml decides consent: no confirmed_at there, no email.

    python -m reqwatch.subscribers unsubscribe ADDRESS
"""

import argparse
import hashlib
import hmac
import os
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

import yaml

from reqwatch.classify import FAMILIES, LEVELS
from reqwatch.config import ROOT
from reqwatch.db import Connection, connect
from reqwatch.digest.slots import EASTERN
from reqwatch.locations import BUCKETS, UNKNOWN
from reqwatch.match import Filters

SUBSCRIBERS_FILE = ROOT / "config" / "subscribers.yaml"


@dataclass(frozen=True)
class Subscriber:
    email: str
    confirmed_at: datetime | None
    filters: Filters


def load_subscribers(path: Path = SUBSCRIBERS_FILE) -> list[Subscriber]:
    """An unconfirmed entry whose address isn't set yet is skipped; a confirmed one is an error."""
    entries = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("subscribers") or []
    if len(entries) > 1:
        raise ValueError("a second subscriber needs a confirm link and one-click unsubscribe first")
    subscribers = []
    for entry in entries:
        confirmed_at = _confirmed_at(entry.get("confirmed_at"))
        email = str(entry.get("email") or "").strip()
        if email == "$ADMIN_EMAIL":  # keeps the address out of the repo
            email = os.environ.get("ADMIN_EMAIL", "").strip()
        if not email and confirmed_at is None:
            continue
        if "@" not in email:
            raise ValueError("a confirmed subscriber has no address; is ADMIN_EMAIL set?")
        subscribers.append(Subscriber(email, confirmed_at, _filters(entry)))
    return subscribers


def load_filters(path: Path = SUBSCRIBERS_FILE) -> Filters:
    """Only the filters, so a preview works before any address is set."""
    entries = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("subscribers") or []
    if not entries:
        raise ValueError(f"no subscriber in {path.name}")
    return _filters(entries[0])


def _filters(entry: dict) -> Filters:
    return Filters(
        _known(entry, "families", [name for name in FAMILIES if name != "OTHER"]),
        _known(entry, "levels", LEVELS),
        _known(entry, "buckets", [name for name in BUCKETS if name != UNKNOWN]),
    )


def _known(entry: dict, name: str, allowed) -> frozenset[str]:
    values = frozenset(entry.get(name) or ())
    if not values or not values <= set(allowed):
        raise ValueError(f"{name} must be one or more of {', '.join(allowed)}")
    return values


def _confirmed_at(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=EASTERN)
    if isinstance(value, date):
        return datetime.combine(value, time(), EASTERN)
    raise ValueError("confirmed_at must be a date, like 2026-12-24")


def hash_email(email: str) -> str:
    key = os.environ.get("EMAIL_HASH_KEY", "").strip()
    if len(key) < 32:
        raise ValueError("EMAIL_HASH_KEY must be set to at least 32 characters")
    return hmac.new(key.encode(), email.strip().lower().encode(), hashlib.sha256).hexdigest()


def sync_subscribers(conn: Connection, subscribers: list[Subscriber]) -> None:
    """Make the database match the file. Nobody who unsubscribed is ever brought back."""
    hashes = [hash_email(subscriber.email) for subscriber in subscribers]
    with conn.transaction():
        conn.execute(
            "UPDATE subscribers SET confirmed_at = NULL"
            " WHERE unsubscribed_at IS NULL AND email_hash <> ALL(%s)",
            [hashes],
        )
        for subscriber, email_hash in zip(subscribers, hashes, strict=True):
            row = conn.execute(
                "INSERT INTO subscribers (email, email_hash, confirmed_at) VALUES (%s, %s, %s)"
                " ON CONFLICT (email_hash) DO UPDATE SET confirmed_at = EXCLUDED.confirmed_at"
                " WHERE subscribers.unsubscribed_at IS NULL RETURNING id",
                [subscriber.email, email_hash, subscriber.confirmed_at],
            ).fetchone()
            if row is None:
                continue  # unsubscribed
            filters = subscriber.filters
            conn.execute(
                "INSERT INTO filters (subscriber_id, families, levels, buckets)"
                " VALUES (%s, %s, %s, %s) ON CONFLICT (subscriber_id) DO UPDATE SET"
                " families = EXCLUDED.families, levels = EXCLUDED.levels,"
                " buckets = EXCLUDED.buckets",
                [
                    row["id"],
                    sorted(filters.families),
                    sorted(filters.levels),
                    sorted(filters.buckets),
                ],
            )


def unsubscribe(conn: Connection, email: str) -> bool:
    """Forget the address but keep its keyed hash, so it can't be added again."""
    with conn.transaction():
        row = conn.execute(
            "UPDATE subscribers SET email = NULL, unsubscribed_at = clock_timestamp()"
            " WHERE email_hash = %s AND unsubscribed_at IS NULL RETURNING id",
            [hash_email(email)],
        ).fetchone()
        if row is not None:
            conn.execute(
                "UPDATE sends SET status = 'dropped' WHERE subscriber_id = %s"
                " AND status = 'pending'",
                [row["id"]],
            )
    return row is not None


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m reqwatch.subscribers")
    parser.add_argument("command", choices=["unsubscribe"])
    parser.add_argument("address")
    args = parser.parse_args()
    with connect() as conn:
        found = unsubscribe(conn, args.address)
    print("YOU'RE OUT. NO MORE EMAIL." if found else "No active subscriber has that address.")


if __name__ == "__main__":
    main()
