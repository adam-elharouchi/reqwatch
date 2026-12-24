"""Send due digests, at most once each (DESIGN.md §6.3).

A finished email is saved as `pending` before Resend is called and marked `sent` after.
A crash in between leaves `pending`, and the next run repeats the same request with the
same idempotency key, so Resend delivers it once.
"""

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol

import httpx

from reqwatch.db import Connection
from reqwatch.digest.build import build_digest
from reqwatch.digest.slots import Slot, latest_slot
from reqwatch.match import Filters, Listing, choose

FROM = "Reqwatch <onboarding@resend.dev>"
RESEND_URL = "https://api.resend.com/emails"
FIRST_DIGEST_WINDOW = timedelta(hours=48)
KEY_LIFETIME = timedelta(hours=24)  # after this Resend forgets the key: never send again

Clock = Callable[[], datetime]


class SendError(Exception):
    """The email may not have gone out. The row stays pending and is tried again."""


class KeyUsedError(SendError):
    """Resend already accepted a different email under this key. Retrying can't help."""


@dataclass(frozen=True, slots=True)
class Email:
    to: str
    subject: str
    html: str
    text: str
    unsubscribe_to: str
    idempotency_key: str


class Sender(Protocol):
    def send(self, email: Email) -> None: ...


class ResendSender:
    def __init__(self, api_key: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": "Reqwatch/1.0"},
            timeout=20,
            transport=transport,
        )

    def send(self, email: Email) -> None:
        payload = {
            "from": FROM,
            "to": [email.to],
            "subject": email.subject,
            "html": email.html,
            "text": email.text,
            "headers": {"List-Unsubscribe": f"<mailto:{email.unsubscribe_to}?subject=UNSUBSCRIBE>"},
        }
        try:
            response = self._http.post(
                RESEND_URL, json=payload, headers={"Idempotency-Key": email.idempotency_key}
            )
        except httpx.HTTPError as exc:
            raise SendError(f"network error: {type(exc).__name__}") from exc
        if response.is_success:
            return
        # Only the error's name: its message can contain the address.
        name = _error_name(response)
        if response.status_code == 409 and name == "invalid_idempotent_request":
            raise KeyUsedError("this digest's key was already used for a different email")
        raise SendError(f"HTTP {response.status_code} {name}".strip())


def _error_name(response: httpx.Response) -> str:
    try:
        return str(response.json().get("name", ""))
    except (ValueError, AttributeError):
        return ""


@dataclass
class Delivery:
    sent: int = 0
    empty: int = 0
    over_cap: int = 0
    dropped: int = 0
    failed: int = 0
    log: list[str] = field(default_factory=list)


def daily_cap() -> int:
    return int(os.environ.get("EMAIL_DAILY_CAP") or 90)


def deliver(
    conn: Connection,
    sender: Sender,
    unsubscribe_to: str,
    cap: int,
    clock: Clock = lambda: datetime.now(UTC),
) -> Delivery:
    """Retry unfinished digests, then create and send the ones that are due."""
    result = Delivery()
    _drop_unsendable(conn, clock(), result)
    for row in _pending(conn):
        _attempt(conn, sender, row, unsubscribe_to, cap, clock, result)
    slot = latest_slot(clock())
    for subscriber in _without_digest(conn, slot):
        send_id = _create(conn, subscriber, slot, unsubscribe_to, clock(), result)
        for row in _pending(conn, send_id) if send_id else ():
            _attempt(conn, sender, row, unsubscribe_to, cap, clock, result)
    return result


def _drop_unsendable(conn: Connection, now: datetime, result: Delivery) -> None:
    with conn.transaction():
        rows = conn.execute(
            "UPDATE sends s SET status = 'dropped' FROM subscribers u"
            " WHERE u.id = s.subscriber_id AND s.status = 'pending' AND (s.created_at <= %s"
            " OR u.confirmed_at IS NULL OR u.unsubscribed_at IS NOT NULL)"
            " RETURNING s.idempotency_key",
            [now - KEY_LIFETIME],
        ).fetchall()
    for row in rows:
        result.dropped += 1
        result.log.append(f"{row['idempotency_key']}: dropped, too old or no longer subscribed")


def _pending(conn: Connection, send_id: int | None = None) -> list[dict]:
    return conn.execute(
        "SELECT s.id, u.email, left(u.email_hash, 10) AS who, s.subject, s.html_body,"
        " s.text_body, s.idempotency_key FROM sends s JOIN subscribers u ON u.id = s.subscriber_id"
        " WHERE s.status = 'pending' AND u.confirmed_at IS NOT NULL AND u.unsubscribed_at IS NULL"
        " AND (%(id)s::bigint IS NULL OR s.id = %(id)s) ORDER BY s.id",
        {"id": send_id},
    ).fetchall()


def _without_digest(conn: Connection, slot: Slot) -> list[dict]:
    return conn.execute(
        "SELECT u.id, left(u.email_hash, 10) AS who, f.families, f.levels, f.buckets"
        " FROM subscribers u JOIN filters f ON f.subscriber_id = u.id"
        " WHERE u.confirmed_at IS NOT NULL AND u.unsubscribed_at IS NULL AND NOT EXISTS ("
        " SELECT 1 FROM sends s WHERE s.subscriber_id = u.id"
        " AND s.digest_date = %s AND s.slot = %s) ORDER BY u.id",
        [slot.day, slot.name],
    ).fetchall()


def _create(
    conn: Connection,
    subscriber: dict,
    slot: Slot,
    unsubscribe_to: str,
    now: datetime,
    result: Delivery,
) -> int | None:
    """Save the finished email. Returns its id, or None when there is nothing to send."""
    with conn.transaction():
        window_end = _value(
            conn, "SELECT max(started_at) AS v FROM runs WHERE status IN ('ok', 'partial')"
        )
        if window_end is None:
            return None
        window_start = _value(
            conn,
            "SELECT max(window_end) AS v FROM sends WHERE subscriber_id = %s",
            subscriber["id"],
        )
        filters = Filters(*(frozenset(subscriber[k]) for k in ("families", "levels", "buckets")))
        listings = choose(
            filters, _new_listings(conn, window_start or now - FIRST_DIGEST_WINDOW, window_end)
        )
        digest = build_digest(listings, slot, now, unsubscribe_to)
        # An 'empty' row uses up the slot, so a job found at 11:00 waits for 16:30.
        row = conn.execute(
            "INSERT INTO sends (subscriber_id, digest_date, slot, idempotency_key, window_end,"
            " posting_ids, subject, html_body, text_body, status, created_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (subscriber_id, digest_date, slot) DO NOTHING RETURNING id",
            [
                subscriber["id"],
                slot.day,
                slot.name,
                f"reqwatch-{subscriber['id']}-{slot.day}-{slot.name}",
                window_end,
                [listing.id for listing in listings],
                digest.subject if digest else "",
                digest.html if digest else "",
                digest.text if digest else "",
                "pending" if digest else "empty",
                now,
            ],
        ).fetchone()
    if digest is None:
        result.empty += 1
        result.log.append(f"{subscriber['who']}: nothing new matches, no email")
        return None
    return row["id"] if row else None


def _new_listings(conn: Connection, after: datetime, until: datetime) -> list[Listing]:
    rows = conn.execute(
        "SELECT p.id, c.name AS company, c.ats, p.title, p.url, p.location_raw, p.location_buckets,"
        " p.family, p.level, p.published_at, p.first_seen_at, p.repost_of IS NOT NULL AS is_repost"
        " FROM postings p JOIN companies c ON c.id = p.company_id"
        " WHERE p.first_seen_at > %s AND p.first_seen_at <= %s"
        " AND NOT p.is_baseline AND p.closed_at IS NULL",
        [after, until],
    )
    return [Listing(**{**row, "location_buckets": tuple(row["location_buckets"])}) for row in rows]


def _attempt(
    conn: Connection,
    sender: Sender,
    row: dict,
    unsubscribe_to: str,
    cap: int,
    clock: Clock,
    result: Delivery,
) -> None:
    sent_today = _value(
        conn, "SELECT count(*) AS v FROM sends WHERE sent_at > %s", clock() - timedelta(hours=24)
    )
    if sent_today >= cap:
        result.over_cap += 1
        result.log.append(f"{row['who']}: not sent, daily cap of {cap} reached")
        return
    email = Email(
        to=row["email"],
        subject=row["subject"],
        html=row["html_body"],
        text=row["text_body"],
        unsubscribe_to=unsubscribe_to,
        idempotency_key=row["idempotency_key"],
    )
    try:
        sender.send(email)
    except KeyUsedError as exc:
        _set_status(conn, row["id"], "dropped", None)
        result.dropped += 1
        result.log.append(f"{row['who']}: dropped, {exc}")
        return
    except SendError as exc:
        result.failed += 1
        result.log.append(f"{row['who']}: failed, will retry: {exc}")
        return
    _set_status(conn, row["id"], "sent", clock())
    result.sent += 1
    result.log.append(f"{row['who']}: sent {row['subject']}")


def _set_status(conn: Connection, send_id: int, status: str, sent_at: datetime | None) -> None:
    with conn.transaction():
        conn.execute(
            "UPDATE sends SET status = %s, sent_at = %s WHERE id = %s", [status, sent_at, send_id]
        )


def _value(conn: Connection, query: str, *params: object):
    row = conn.execute(query, params).fetchone()
    assert row is not None
    return row["v"]
