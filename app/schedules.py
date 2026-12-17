"""Schedules (after FamilyFrame's schedules): at set times on set days the screen shows a chosen mode,
e.g. Calendar on weekday mornings, Photos in the evening. Table from migration 010.
A mode picked by hand on a phone wins for 30 minutes; outside every schedule the screen shows the Dashboard."""
import json
import sqlite3
from datetime import datetime

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]   # bit 0 = Monday (datetime.weekday())
MAX_SCHEDULES = 12
_NOW = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"


def all_schedules(conn: sqlite3.Connection) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM schedules ORDER BY position, start_time, id"):
        try:
            mode = (json.loads(r["scenes"]) or ["dashboard"])[0]
        except (ValueError, IndexError):
            mode = "dashboard"
        out.append({**dict(r), "mode": mode, "day_names": [d for i, d in enumerate(DAYS) if r["days"] >> i & 1]})
    return out


def _within(start: str, end: str, hhmm: str) -> bool:
    return start <= hhmm < end if start <= end else (hhmm >= start or hhmm < end)   # end < start: crosses midnight


def active_mode(conn, now: datetime | None = None) -> str | None:
    now = now or datetime.now()
    hhmm = now.strftime("%H:%M")
    for s in all_schedules(conn):
        if not s["enabled"]:
            continue
        # A window that crosses midnight belongs to the day it started.
        day = now.weekday()
        if s["start_time"] > s["end_time"] and hhmm < s["end_time"]:
            day = (day - 1) % 7
        if s["days"] >> day & 1 and _within(s["start_time"], s["end_time"], hhmm):
            return s["mode"]
    return None


def create(conn, name: str, days: list[int], start: str, end: str, mode: str) -> int | None:
    from app import modes, settings
    name = (name or "").strip()[:40] or "Schedule"
    mask = sum(1 << d for d in set(days) if 0 <= d < 7)
    if not mask or not settings.valid_hhmm(start) or not settings.valid_hhmm(end) or start == end:
        return None
    if mode not in modes.MODES or conn.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] >= MAX_SCHEDULES:
        return None
    return conn.execute(f"INSERT INTO schedules (name, days, start_time, end_time, scenes, created_at, updated_at) "
                        f"VALUES (?, ?, ?, ?, ?, {_NOW}, {_NOW})", (name, mask, start, end, json.dumps([mode]))).lastrowid


def toggle(conn, sid: int) -> None:
    conn.execute(f"UPDATE schedules SET enabled = 1 - enabled, updated_at = {_NOW} WHERE id = ?", (sid,))


def delete(conn, sid: int) -> None:
    conn.execute("DELETE FROM schedules WHERE id = ?", (sid,))
