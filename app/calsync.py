"""Fetch external calendars (Google "secret address in iCal format") into calendar_cache.

Run by family-dashboard-calsync.timer every 15 minutes. URLs come from the environment
(loaded by systemd from /etc/family-dashboard/secrets.env, never from Git):

  GOOGLE_ICAL_URL_1=https://calendar.google.com/calendar/ical/.../basic.ics
  GOOGLE_ICAL_LABEL_1=Mom's calendar        (optional)
  GOOGLE_ICAL_COLOR_1=#7aa6d8               (optional)
  ... _2 for a second calendar.

On failure the previous copy is kept, so the screen never goes blank.
"""
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta

import icalendar
import recurring_ical_events

from app import db

DAYS_AHEAD = 30
DEFAULT_COLORS = ["#7aa6d8", "#9b7ad8", "#d87a9b"]
MAX_BYTES = 10 * 1024 * 1024


def sources() -> list[tuple[str, str, str, str]]:
    out = []
    for i in range(1, 6):
        url = os.environ.get(f"GOOGLE_ICAL_URL_{i}", "").strip()
        if url:
            out.append((f"GOOGLE_ICAL_URL_{i}", url,
                        os.environ.get(f"GOOGLE_ICAL_LABEL_{i}", f"Google {i}"),
                        os.environ.get(f"GOOGLE_ICAL_COLOR_{i}", DEFAULT_COLORS[(i - 1) % 3])))
    return out


def _local(value) -> tuple[str, bool]:
    """iCal date/datetime -> (local naive ISO string, all_day)."""
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone().replace(tzinfo=None)
        return value.strftime("%Y-%m-%dT%H:%M"), False
    return value.isoformat(), True


def parse(ics: bytes, start: date, days: int) -> list[dict]:
    cal = icalendar.Calendar.from_ical(ics)
    rows = []
    for ev in recurring_ical_events.of(cal).between(start, start + timedelta(days=days)):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        starts, all_day = _local(ev.decoded("DTSTART"))
        ends = None
        if ev.get("DTEND") is not None and not all_day:
            ends, _ = _local(ev.decoded("DTEND"))
        rows.append({"uid": str(ev.get("UID", "")), "title": str(ev.get("SUMMARY", "(busy)"))[:200],
                     "starts_at": starts, "ends_at": ends, "all_day": int(all_day)})
        # Multi-day all-day events: also show them on each following day in range.
        if all_day and ev.get("DTEND") is not None:
            last = ev.decoded("DTEND")
            d = date.fromisoformat(starts) + timedelta(days=1)
            while d < last and d < start + timedelta(days=days):
                if d >= start:
                    rows.append({**rows[-1], "starts_at": d.isoformat()})
                d += timedelta(days=1)
    return rows


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "family-dashboard-calsync"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("calendar too large")
    return data


def sync_one(conn, key, url, label, color, fetcher=fetch) -> str | None:
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    conn.execute("INSERT INTO calendar_sync (source, label, color) VALUES (?, ?, ?) "
                 "ON CONFLICT(source) DO UPDATE SET label = excluded.label, color = excluded.color",
                 (key, label, color))
    try:
        rows = parse(fetcher(url), date.today(), DAYS_AHEAD)
    except Exception as exc:  # keep the old copy; record why
        # Never log the URL itself: it is a secret.
        err = f"{type(exc).__name__}: {str(exc)[:200]}".replace(url, "<url>")
        conn.execute("UPDATE calendar_sync SET last_error = ? WHERE source = ?", (err, key))
        return err
    conn.execute("DELETE FROM calendar_cache WHERE source = ?", (key,))
    conn.executemany(
        "INSERT INTO calendar_cache (source, uid, title, starts_at, ends_at, all_day) VALUES (?, ?, ?, ?, ?, ?)",
        [(key, r["uid"], r["title"], r["starts_at"], r["ends_at"], r["all_day"]) for r in rows])
    conn.execute("UPDATE calendar_sync SET last_ok_at = ?, last_error = NULL WHERE source = ?", (now, key))
    return None


def main() -> int:
    db.migrate()
    srcs = sources()
    failures = 0
    with db.get_conn() as conn:
        # Forget calendars that were removed from secrets.env.
        keys = {s[0] for s in srcs}
        for (old,) in conn.execute("SELECT source FROM calendar_sync").fetchall():
            if old not in keys:
                conn.execute("DELETE FROM calendar_cache WHERE source = ?", (old,))
                conn.execute("DELETE FROM calendar_sync WHERE source = ?", (old,))
        for key, url, label, color in srcs:
            err = sync_one(conn, key, url, label, color)
            print(f"{key} ({label}): {'ok' if err is None else 'FAILED ' + err}")
            failures += err is not None
    if not srcs:
        print("No GOOGLE_ICAL_URL_n set; nothing to sync.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
