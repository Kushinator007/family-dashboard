"""SQLite access and schema migrations.

The database lives outside the repo (DASHBOARD_DB, default
/var/lib/family-dashboard/dashboard.db). Migrations are numbered .sql files in
app/migrations, applied in order and recorded in PRAGMA user_version.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
DEFAULT_DB = "/var/lib/family-dashboard/dashboard.db"


def db_path() -> str:
    return os.environ.get("DASHBOARD_DB", DEFAULT_DB)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def get_conn():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def migrate() -> int:
    """Apply pending migrations. Returns the resulting schema version.

    Each file and its user_version bump run in one transaction, so a failure or power cut
    leaves the database at the previous version, never half-migrated.
    """
    files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
    conn = connect()
    try:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for f in files:
            version = int(f.name[:3])
            if version <= current:
                continue
            try:
                conn.executescript(f"BEGIN;\n{f.read_text()}\n;PRAGMA user_version = {version};\nCOMMIT;")
            except Exception:
                if conn.in_transaction:
                    conn.rollback()
                raise
            current = version
        return current
    finally:
        conn.close()
