"""Reminder (task) queries."""
import sqlite3
from datetime import date, datetime, timedelta, timezone

MAX_TITLE = 200
MAX_NOTES = 2000


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_midnight_utc(days_ago: int = 0) -> str:
    """UTC timestamp of local midnight `days_ago` days ago (device time zone)."""
    local_midnight = datetime.combine(date.today() - timedelta(days=days_ago), datetime.min.time()).astimezone()
    return local_midnight.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_SELECT = """SELECT t.*, u.name AS assignee_name, u.color AS assignee_color
             FROM tasks t LEFT JOIN users u ON u.id = t.assignee_user_id
             WHERE t.deleted_at IS NULL"""
_ORDER = " ORDER BY t.due_date IS NULL, t.due_date, t.created_at"


def open_tasks(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(_SELECT + " AND t.completed_at IS NULL" + _ORDER).fetchall()


def completed_since(conn: sqlite3.Connection, since_utc: str) -> list[sqlite3.Row]:
    return conn.execute(
        _SELECT + " AND t.completed_at >= ? ORDER BY t.completed_at DESC", (since_utc,)
    ).fetchall()


def get_task(conn: sqlite3.Connection, task_id: int) -> sqlite3.Row | None:
    return conn.execute(_SELECT + " AND t.id = ?", (task_id,)).fetchone()


def clean(title: str, notes: str = "") -> tuple[str, str]:
    return title.strip()[:MAX_TITLE], notes.strip()[:MAX_NOTES]


def valid_due(due: str | None) -> str | None:
    if not due:
        return None
    try:
        return date.fromisoformat(due).isoformat()
    except ValueError:
        return None


def create(conn, title, notes, due, assignee_id, user_id) -> int:
    cur = conn.execute(
        "INSERT INTO tasks (title, notes, due_date, assignee_user_id, created_by) VALUES (?, ?, ?, ?, ?)",
        (title, notes, due, assignee_id, user_id),
    )
    return cur.lastrowid


def update(conn, task_id, title, notes, due, assignee_id) -> None:
    conn.execute(
        "UPDATE tasks SET title = ?, notes = ?, due_date = ?, assignee_user_id = ?, updated_at = ? "
        "WHERE id = ? AND deleted_at IS NULL",
        (title, notes, due, assignee_id, now_utc(), task_id),
    )


def toggle(conn, task_id, user_id) -> None:
    row = conn.execute("SELECT completed_at FROM tasks WHERE id = ? AND deleted_at IS NULL", (task_id,)).fetchone()
    if row is None:
        return
    if row["completed_at"]:
        conn.execute("UPDATE tasks SET completed_at = NULL, completed_by = NULL, updated_at = ? WHERE id = ?",
                     (now_utc(), task_id))
    else:
        conn.execute("UPDATE tasks SET completed_at = ?, completed_by = ?, updated_at = ? WHERE id = ?",
                     (now_utc(), user_id, now_utc(), task_id))


def soft_delete(conn, task_id) -> None:
    conn.execute("UPDATE tasks SET deleted_at = ? WHERE id = ?", (now_utc(), task_id))


def audit(conn, user_id, source, action, target="") -> None:
    conn.execute("INSERT INTO audit_log (user_id, source, action, target) VALUES (?, ?, ?, ?)",
                 (user_id, source, action, str(target)))
