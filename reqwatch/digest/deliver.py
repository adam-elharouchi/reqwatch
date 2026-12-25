"""What `ingest`, `--to-self` and `--preview` run."""

import os
from datetime import datetime

from reqwatch.db import Connection
from reqwatch.digest.build import Digest, build_digest
from reqwatch.digest.send import (
    FIRST_DIGEST_WINDOW,
    Delivery,
    ResendSender,
    daily_cap,
    deliver,
    new_listings,
)
from reqwatch.digest.slots import latest_slot
from reqwatch.match import choose
from reqwatch.subscribers import load_filters, load_subscribers, sync_subscribers


class SetupError(Exception):
    """Someone should get email, but a setting is missing."""


def deliver_due(conn: Connection) -> Delivery | None:
    """None when nobody in config/subscribers.yaml has confirmed."""
    subscribers = load_subscribers()
    if not any(subscriber.confirmed_at for subscriber in subscribers):
        with conn.transaction():
            conn.execute(
                "UPDATE subscribers SET confirmed_at = NULL WHERE confirmed_at IS NOT NULL"
            )
        return None
    missing = [
        name
        for name in ("ADMIN_EMAIL", "RESEND_API_KEY", "EMAIL_HASH_KEY")
        if not os.environ.get(name, "").strip()
    ]
    if missing:
        raise SetupError(f"email is on, but not set: {', '.join(missing)}")
    sync_subscribers(conn, subscribers)
    sender = ResendSender(os.environ["RESEND_API_KEY"].strip())
    return deliver(conn, sender, os.environ["ADMIN_EMAIL"].strip(), daily_cap())


def preview(conn: Connection, now: datetime) -> Digest | None:
    """The digest for the last 48 hours. Sends nothing, saves nothing, needs no settings."""
    listings = choose(load_filters(), new_listings(conn, now - FIRST_DIGEST_WINDOW, now))
    unsubscribe_to = os.environ.get("ADMIN_EMAIL", "").strip() or "you@example.com"
    return build_digest(listings, latest_slot(now), now, unsubscribe_to)
