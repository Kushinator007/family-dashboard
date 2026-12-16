"""Reminder (task) queries."""
import sqlite3
from datetime import date, datetime, timedelta, timezone

MAX_TITLE = 200
MAX_NOTES = 2000
SHOW_OPTIONS = {"always": "Right away (until it's done)", "0": "On its due day",
                "1": "1 day before it's due", "3": "3 days before it's due", "7": "1 week before it's due"}
REPEATS = {"": "Doesn't repeat", "daily": "Every day", "weekdays": "Every weekday (Mon-Fri)",
           "weekly": "Every week", "monthly": "Every month"}


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_midnight_utc(days_ago: int = 0) -> str:
    """UTC timestamp of local midnight `days_ago` days ago (device time zone)."""
    local_midnight = datetime.combine(date.today() - timedelta(days=days_ago), datetime.min.time()).astimezone()
    return local_midnight.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_SELECT = """SELECT t.*, u.name AS assignee_name, u.color AS assignee_color
             FROM tasks t LEFT JOIN users u ON u.id = t.assignee_user_id
             WHERE t.deleted_at IS NULL"""
_ORDER = " ORDER BY t.important DESC, t.due_date IS NULL, t.due_date, t.due_time IS NULL, t.due_time, t.created_at"


# On screen when its "show from" window has started, except the next copy of a repeating reminder
# that was just ticked off: the ticked one stays on screen (ticked) until the next one is due.
_WINDOW = ("(t.show_from IS NULL OR t.due_date IS NULL"
           " OR date(t.due_date, '-' || t.show_from || ' days') <= :today)")
_WAITING_NEXT = ("(t.due_date > :today AND EXISTS (SELECT 1 FROM tasks p WHERE p.next_id = t.id"
                 " AND p.completed_at IS NOT NULL AND p.deleted_at IS NULL))")
_VISIBLE = f"({_WINDOW} AND NOT {_WAITING_NEXT})"


def open_tasks(conn: sqlite3.Connection, today: str | None = None) -> list[sqlite3.Row]:
    """Open reminders. With `today`, only those whose "show on screen" window has started."""
    if today is None:
        return conn.execute(_SELECT + " AND t.completed_at IS NULL" + _ORDER).fetchall()
    return conn.execute(_SELECT + " AND t.completed_at IS NULL AND " + _VISIBLE + _ORDER,
                        {"today": today}).fetchall()


def upcoming(conn: sqlite3.Connection, today: str) -> list[sqlite3.Row]:
    """Open reminders not on the screen yet (their window starts later)."""
    # The next copy of a just-ticked repeating reminder isn't listed: the ticked one shows "next ...".
    return conn.execute(_SELECT + f" AND t.completed_at IS NULL AND NOT {_WINDOW} AND NOT {_WAITING_NEXT}"
                        + _ORDER, {"today": today}).fetchall()


def parse_show(value: str | None, repeat: str) -> int | None:
    """Form value -> show_from. Missing value: one-offs right away, repeating on their day (older forms)."""
    if value == "always":
        return None
    if value in ("0", "1", "3", "7"):
        return int(value)
    return 0 if repeat else None


def completed_since(conn: sqlite3.Connection, since_utc: str) -> list[sqlite3.Row]:
    return conn.execute(
        _SELECT + " AND t.completed_at >= ? ORDER BY t.completed_at DESC", (since_utc,)
    ).fetchall()


def checked_list(conn: sqlite3.Connection, since_utc: str, today: str) -> list[sqlite3.Row]:
    """Reminders shown ticked in the main list: done since `since_utc` (local midnight), plus
    repeating ones whose next occurrence hasn't come yet (they stay ticked until then)."""
    return conn.execute(
        """SELECT t.*, u.name AS assignee_name, u.color AS assignee_color, n.due_date AS next_due
           FROM tasks t LEFT JOIN users u ON u.id = t.assignee_user_id
           LEFT JOIN tasks n ON n.id = t.next_id AND n.deleted_at IS NULL AND n.completed_at IS NULL
           WHERE t.deleted_at IS NULL AND t.completed_at IS NOT NULL
             AND (t.completed_at >= ? OR (t.repeat != '' AND n.due_date > ?))
           ORDER BY t.completed_at DESC""", (since_utc, today)).fetchall()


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


def valid_time(value: str | None) -> str | None:
    import re
    return value if value and re.match(r"^([01]\d|2[0-3]):[0-5]\d$", value) else None


def alerts(conn: sqlite3.Connection, now: datetime | None = None) -> list[sqlite3.Row]:
    """Open timed reminders whose moment has come (today or overdue) and that aren't snoozed."""
    now = now or datetime.now()
    today, hhmm = now.date().isoformat(), now.strftime("%H:%M")
    now_utc_s = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return conn.execute(
        _SELECT + " AND t.completed_at IS NULL AND t.due_time IS NOT NULL AND t.due_date IS NOT NULL"
        " AND (t.due_date < ? OR (t.due_date = ? AND t.due_time <= ?))"
        " AND (t.snooze_until IS NULL OR t.snooze_until <= ?)" + _ORDER,
        (today, today, hhmm, now_utc_s)).fetchall()


def snooze(conn, task_id: int, minutes: int = 10) -> None:
    until = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute("UPDATE tasks SET snooze_until = ? WHERE id = ? AND deleted_at IS NULL", (until, task_id))


def valid_repeat(repeat: str | None) -> str:
    return repeat if repeat in REPEATS else ""


def step(d: date, repeat: str) -> date:
    if repeat == "daily":
        return d + timedelta(days=1)
    if repeat == "weekdays":
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return d
    if repeat == "weekly":
        return d + timedelta(days=7)
    raise ValueError(repeat)


def next_due(due: str | None, repeat: str, today: date | None = None) -> str:
    """Next occurrence strictly after today (and after the current due date).
    Monthly keeps the original day of month, clamped to short months (Jan 31 -> Feb 28 -> Mar 31)."""
    today = today or date.today()
    start = date.fromisoformat(due) if due else today
    if repeat == "monthly":
        n, d = 1, start
        while d <= today or d <= start:
            y, m = divmod(start.month - 1 + n, 12)
            d = _month_day(start.year + y, m + 1, start.day)
            n += 1
        return d.isoformat()
    d = step(start, repeat)
    while d <= today:
        d = step(d, repeat)
    return d.isoformat()


def _month_day(y: int, m: int, day: int) -> date:
    for dd in (day, 30, 29, 28):
        try:
            return date(y, m, dd)
        except ValueError:
            continue
    raise ValueError((y, m, day))


_AUTO = object()


def create(conn, title, notes, due, assignee_id, user_id, repeat: str = "", due_time: str | None = None,
           show_from=_AUTO, important: bool = False) -> int:
    if (repeat or due_time) and not due:
        due = date.today().isoformat()
    if show_from is _AUTO:
        show_from = 0 if repeat else None
    cur = conn.execute(
        "INSERT INTO tasks (title, notes, due_date, assignee_user_id, created_by, repeat, due_time, show_from, important) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (title, notes, due, assignee_id, user_id, repeat, due_time, show_from, int(bool(important))),
    )
    return cur.lastrowid


def update(conn, task_id, title, notes, due, assignee_id, repeat: str = "", due_time: str | None = None,
           show_from=_AUTO, important: bool = False) -> None:
    if (repeat or due_time) and not due:
        due = date.today().isoformat()
    if show_from is _AUTO:
        show_from = 0 if repeat else None
    conn.execute(
        "UPDATE tasks SET title = ?, notes = ?, due_date = ?, assignee_user_id = ?, repeat = ?, due_time = ?, "
        "show_from = ?, important = ?, snooze_until = NULL, updated_at = ? WHERE id = ? AND deleted_at IS NULL",
        (title, notes, due, assignee_id, repeat, due_time, show_from, int(bool(important)), now_utc(), task_id),
    )
    # Keep an already-created next occurrence of a repeating reminder in step with the edit.
    conn.execute(
        "UPDATE tasks SET title = ?, notes = ?, assignee_user_id = ?, due_time = ?, show_from = ?, important = ? "
        "WHERE id = (SELECT next_id FROM tasks WHERE id = ?) AND completed_at IS NULL AND deleted_at IS NULL",
        (title, notes, assignee_id, due_time, show_from, int(bool(important)), task_id))


def toggle(conn, task_id, user_id) -> None:
    row = conn.execute("SELECT * FROM tasks WHERE id = ? AND deleted_at IS NULL", (task_id,)).fetchone()
    if row is None:
        return
    if row["completed_at"]:
        # Undo: also remove the next occurrence it created, if nobody has ticked that off yet.
        if row["next_id"]:
            conn.execute("UPDATE tasks SET deleted_at = ? WHERE id = ? AND completed_at IS NULL",
                         (now_utc(), row["next_id"]))
        conn.execute("UPDATE tasks SET completed_at = NULL, completed_by = NULL, next_id = NULL, updated_at = ? "
                     "WHERE id = ?", (now_utc(), task_id))
        return
    next_id = None
    if row["repeat"]:
        cur = conn.execute(
            "INSERT INTO tasks (title, notes, due_date, assignee_user_id, created_by, repeat, due_time, "
            "show_from, important) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (row["title"], row["notes"], next_due(row["due_date"], row["repeat"]), row["assignee_user_id"],
             row["created_by"], row["repeat"], row["due_time"], row["show_from"], row["important"]))
        next_id = cur.lastrowid
    conn.execute("UPDATE tasks SET completed_at = ?, completed_by = ?, next_id = ?, updated_at = ? WHERE id = ?",
                 (now_utc(), user_id, next_id, now_utc(), task_id))


def soft_delete(conn, task_id) -> None:
    """Delete a reminder. For a repeating one this also deletes its upcoming copies, so it stops."""
    ids, seen, cur = [task_id], {task_id}, task_id
    while True:
        row = conn.execute("SELECT next_id FROM tasks WHERE id = ?", (cur,)).fetchone()
        if row is None or row["next_id"] is None or row["next_id"] in seen:
            break
        cur = row["next_id"]
        seen.add(cur)
        ids.append(cur)
    conn.execute("UPDATE tasks SET deleted_at = ? WHERE id = ?", (now_utc(), task_id))
    for i in ids[1:]:
        conn.execute("UPDATE tasks SET deleted_at = ? WHERE id = ? AND completed_at IS NULL", (now_utc(), i))


def audit(conn, user_id, source, action, target="") -> None:
    conn.execute("INSERT INTO audit_log (user_id, source, action, target) VALUES (?, ?, ?, ?)",
                 (user_id, source, action, str(target)))
