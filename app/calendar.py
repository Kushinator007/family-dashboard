"""Calendar: local events plus a read-only cache of external (Google iCal) calendars.

All times are naive local time of the device ("YYYY-MM-DDTHH:MM"); all-day items
store just the date. The Pi's time zone is the family's time zone.
"""
import sqlite3
from datetime import date, datetime, timedelta

MAX_TITLE = 200
LOCAL_COLOR = "#e53935"   # events for everyone (no owner): red accent


def parse_form(day: str, start_time: str, end_time: str) -> tuple[str, str | None, bool] | None:
    """Turn form fields into (starts_at, ends_at, all_day); None if invalid."""
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return None
    if not start_time:
        return d.isoformat(), None, True
    try:
        start = datetime.combine(d, datetime.strptime(start_time, "%H:%M").time())
        end = datetime.combine(d, datetime.strptime(end_time, "%H:%M").time()) if end_time else None
    except ValueError:
        return None
    if end and end <= start:
        end = None
    return start.strftime("%Y-%m-%dT%H:%M"), end.strftime("%Y-%m-%dT%H:%M") if end else None, False


def day_label(d: date, today: date) -> str:
    if d == today:
        return "Today"
    if d == today + timedelta(days=1):
        return "Tomorrow"
    if d < today + timedelta(days=7):
        return d.strftime("%A")
    return f"{d.strftime('%a')} {d.strftime('%b')} {d.day}"


def time_label(item: dict) -> str:
    if item["all_day"]:
        return "All day"
    t = datetime.fromisoformat(item["starts_at"])
    return t.strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")


def agenda(conn: sqlite3.Connection, start: date, days: int, now: datetime | None = None) -> list[dict]:
    """Events from `start` for `days` days, local and external, sorted.

    Timed events that already ended today are dropped.
    """
    now = now or datetime.now()
    lo = start.isoformat()
    hi = (start + timedelta(days=days)).isoformat()
    items: list[dict] = []
    for r in conn.execute(
        """SELECT e.id, e.title, e.notes, e.starts_at, e.ends_at, e.all_day, u.name AS owner, u.color AS owner_color
           FROM events e LEFT JOIN users u ON u.id = e.owner_user_id
           WHERE e.deleted_at IS NULL AND e.starts_at >= ? AND e.starts_at < ?""", (lo, hi)):
        items.append({**dict(r), "source": "local", "color": r["owner_color"] or LOCAL_COLOR, "editable": True})
    for r in conn.execute(
        """SELECT c.uid AS id, c.title, '' AS notes, c.starts_at, c.ends_at, c.all_day, s.label AS owner, s.color
           FROM calendar_cache c LEFT JOIN calendar_sync s ON s.source = c.source
           WHERE c.starts_at >= ? AND c.starts_at < ?""", (lo, hi)):
        items.append({**dict(r), "source": "google", "color": r["color"] or "#888888", "editable": False})

    out = []
    for it in items:
        if not it["all_day"]:
            start_dt = datetime.fromisoformat(it["starts_at"])
            # Events without an end time count as one hour long.
            end = datetime.fromisoformat(it["ends_at"]) if it["ends_at"] else start_dt + timedelta(hours=1)
            if end < now and end.date() == now.date():
                continue
        it["day"] = date.fromisoformat(it["starts_at"][:10])
        it["day_label"] = day_label(it["day"], start)
        it["time_label"] = time_label(it)
        out.append(it)
    # All-day first within a day, then by start time.
    out.sort(key=lambda i: (i["starts_at"][:10], not i["all_day"], i["starts_at"]))
    return out


def get_event(conn, event_id: int):
    return conn.execute("SELECT * FROM events WHERE id = ? AND deleted_at IS NULL", (event_id,)).fetchone()


def create(conn, title, starts_at, ends_at, all_day, owner_id, user_id) -> int:
    return conn.execute(
        "INSERT INTO events (title, starts_at, ends_at, all_day, owner_user_id, created_by) VALUES (?, ?, ?, ?, ?, ?)",
        (title, starts_at, ends_at, int(all_day), owner_id, user_id)).lastrowid


def update(conn, event_id, title, starts_at, ends_at, all_day, owner_id) -> None:
    conn.execute(
        "UPDATE events SET title = ?, starts_at = ?, ends_at = ?, all_day = ?, owner_user_id = ?, "
        "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ? AND deleted_at IS NULL",
        (title, starts_at, ends_at, int(all_day), owner_id, event_id))


def soft_delete(conn, event_id) -> None:
    conn.execute("UPDATE events SET deleted_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?", (event_id,))


def sync_status(conn) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM calendar_sync ORDER BY source").fetchall()



def month_view(conn, today: date) -> dict:
    """Calendar mode: the weeks covering this month (Sunday first, with the neighbouring months' days greyed),
    each day with its events. Calendar events only, no reminders (Anton, 2026-12-17)."""
    import calendar as _cal
    days = list(_cal.Calendar(firstweekday=6).itermonthdates(today.year, today.month))
    first, last = days[0], days[-1]
    events = agenda(conn, first, (last - first).days + 1, now=datetime.combine(first, datetime.min.time()))
    by_day: dict[date, list[dict]] = {}
    for e in events:
        by_day.setdefault(e["day"], []).append(e)
    cells = [{"date": d, "day": d.day, "other": d.month != today.month, "today": d == today,
              "events": by_day.get(d, [])} for d in days]
    weeks = [cells[i:i + 7] for i in range(0, len(cells), 7)]
    return {"month_name": today.strftime("%B"), "year": today.year, "weeks": weeks,
            "weekdays": ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]}
