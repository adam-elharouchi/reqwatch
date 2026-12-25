"""Postgres connection. Plain SQL, no ORM."""

import os
from typing import Any

import psycopg
from psycopg.rows import DictRow, dict_row

import reqwatch.config  # noqa: F401  (loads .env)

Connection = psycopg.Connection[DictRow]


def connect(url: str | None = None) -> Connection:
    """Open DATABASE_URL. Every write goes through an explicit `conn.transaction()`."""
    url = url or os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("DATABASE_URL is not set. Copy .env.example to .env first.")
    # Neon's pooler can't keep prepared statements between transactions.
    options: dict[str, Any] = {"prepare_threshold": None, "connect_timeout": 30}
    return psycopg.connect(url, autocommit=True, row_factory=dict_row, **options)
