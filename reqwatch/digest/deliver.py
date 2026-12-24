"""Settings check + sync + send: what both `ingest` and `--to-self` run."""

import os

from reqwatch.db import Connection
from reqwatch.digest.send import Delivery, ResendSender, daily_cap, deliver
from reqwatch.subscribers import load_subscribers, sync_subscribers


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
