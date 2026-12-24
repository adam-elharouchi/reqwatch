"""python -m reqwatch.db.migrate: apply numbered SQL files, each one once."""

from pathlib import Path

from reqwatch.db import Connection, connect

MIGRATIONS = Path(__file__).parent / "migrations"


def migrate(conn: Connection) -> list[str]:
    """Apply what's missing in one transaction, so a failure leaves nothing half done."""
    applied = []
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('reqwatch.migrate'))")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row["name"] for row in conn.execute("SELECT name FROM schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name not in done:
                conn.execute(path.read_bytes())
                conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", [path.name])
                applied.append(path.name)
    return applied


def main() -> None:
    with connect() as conn:
        applied = migrate(conn)
    print("applied: " + ", ".join(applied) if applied else "database is up to date")


if __name__ == "__main__":
    main()
