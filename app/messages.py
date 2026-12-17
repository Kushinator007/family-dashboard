"""Family messages to the screen, after FamilyFrame's messages: a banner over every screen, or full screen.
Table from migration 010. A message shows until someone taps it away on the screen, it expires, or it's removed."""
import sqlite3
from datetime import datetime, timedelta, timezone

STYLES = {"banner": "Banner across the top", "fullscreen": "Full screen"}
DURATIONS = {"1": "1 hour", "4": "4 hours", "24": "Today (24 hours)", "168": "A week", "0": "Until dismissed"}


def _utc(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def create(conn, text: str, style: str, hours: str, user_id, from_name: str) -> int | None:
    text = (text or "").strip()[:200]
    if not text:
        return None
    style = style if style in STYLES else "banner"
    expires = None
    if hours in DURATIONS and hours != "0":
        expires = _utc(datetime.now(timezone.utc) + timedelta(hours=int(hours)))
    return conn.execute(
        "INSERT INTO messages (text, style, from_name, expires_at, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (text, style, from_name[:40], expires, user_id, _utc(datetime.now(timezone.utc)))).lastrowid


def active(conn: sqlite3.Connection, now: datetime | None = None) -> list[sqlite3.Row]:
    now_s = _utc(now or datetime.now(timezone.utc))
    return conn.execute("SELECT * FROM messages WHERE dismissed = 0 AND (expires_at IS NULL OR expires_at > ?) "
                        "ORDER BY created_at DESC, id DESC", (now_s,)).fetchall()


def recent(conn, limit: int = 10) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM messages ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)).fetchall()


def dismiss(conn, message_id: int) -> None:
    conn.execute("UPDATE messages SET dismissed = 1 WHERE id = ?", (message_id,))
