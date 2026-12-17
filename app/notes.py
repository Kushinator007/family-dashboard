"""Sticky notes for notes mode. Edited from the phone's Notes tab; shown full screen as a noticeboard."""
import sqlite3

COLORS = {"yellow": "#5c5426", "green": "#2f4a2c", "blue": "#26405a", "pink": "#5a2f3a", "white": "#e9e9e9"}
MAX_NOTES = 12      # what fits on the 1024x600 screen
MAX_LEN = 300


def active(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT n.*, u.name AS author FROM notes n LEFT JOIN users u ON u.id = n.created_by "
        "WHERE n.deleted_at IS NULL ORDER BY n.pinned DESC, n.updated_at DESC, n.id DESC").fetchall()


def get(conn, note_id: int):
    return conn.execute("SELECT * FROM notes WHERE id = ? AND deleted_at IS NULL", (note_id,)).fetchone()


def clean(body: str, color: str) -> tuple[str, str]:
    return (body or "").strip()[:MAX_LEN], color if color in COLORS else "yellow"


def create(conn, body: str, color: str, user_id) -> int | None:
    body, color = clean(body, color)
    if not body:
        return None
    return conn.execute("INSERT INTO notes (body, color, created_by) VALUES (?, ?, ?)", (body, color, user_id)).lastrowid


def update(conn, note_id: int, body: str, color: str) -> None:
    body, color = clean(body, color)
    if body:
        conn.execute("UPDATE notes SET body = ?, color = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
                     "WHERE id = ? AND deleted_at IS NULL", (body, color, note_id))


def toggle_pin(conn, note_id: int) -> None:
    conn.execute("UPDATE notes SET pinned = 1 - pinned WHERE id = ? AND deleted_at IS NULL", (note_id,))


def to_top(conn, note_id: int) -> None:
    conn.execute("UPDATE notes SET updated_at = strftime('%Y-%m-%dT%H:%M:%f', 'now') WHERE id = ? AND deleted_at IS NULL",
                 (note_id,))


def delete(conn, note_id: int) -> None:
    conn.execute("UPDATE notes SET deleted_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?", (note_id,))
