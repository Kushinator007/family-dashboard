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
    """Apply pending migrations. Returns the resulting schema version."""
    files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
    with get_conn() as conn:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for f in files:
            version = int(f.name[:3])
            if version <= current:
                continue
            conn.executescript(f.read_text())
            conn.execute(f"PRAGMA user_version = {version}")
            current = version
        return current
