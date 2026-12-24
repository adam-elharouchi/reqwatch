"""Every test here gets an empty database, never the one in DATABASE_URL."""

import os

import psycopg
import pytest

from reqwatch.db import connect
from reqwatch.db.migrate import migrate

DEFAULT_URL = "postgresql://reqwatch:reqwatch@localhost:5433/reqwatch_test"
URL = os.environ.get("TEST_DATABASE_URL") or DEFAULT_URL
NAME = psycopg.conninfo.conninfo_to_dict(URL)["dbname"]
TABLES = "clicks, sends, filters, subscribers, postings, runs, companies"


@pytest.fixture(scope="session")
def database():
    assert NAME.endswith("_test"), "refusing to empty a database not named *_test"
    try:
        with psycopg.connect(
            psycopg.conninfo.make_conninfo(URL, dbname="postgres"),
            autocommit=True,
            connect_timeout=3,
        ) as server:
            if not server.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", [NAME]
            ).fetchone():
                server.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(_name()))
    except psycopg.OperationalError:
        if os.environ.get("CI"):
            raise
        pytest.skip("no local Postgres; run: docker compose up -d db")
    with connect(URL) as conn:
        migrate(conn)
    return URL


def _name():
    return psycopg.sql.Identifier(NAME)


@pytest.fixture
def conn(database):
    with connect(database) as connection:
        connection.execute(f"TRUNCATE {TABLES} RESTART IDENTITY")
        yield connection
