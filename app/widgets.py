"""Family dashboard (after FamilyFrame's "Family dashboard" scene): a 3x2 grid of widget cards whose
slots are chosen on the phone (Settings → Family dashboard). Data for every widget is cheap SQLite reads."""
import json
import random
import sqlite3
from datetime import date, datetime, timedelta

from app import calendar, lists, notes, photos, settings, tasks, weather

WIDGETS = {
    "clock": "Clock and date",
    "agenda": "Coming up (calendar)",
    "month": "This month",
    "list": "First list",
    "notes": "Sticky notes",
    "reminders": "Reminders",
    "weather": "Weather",
    "countdown": "Countdown to the next holiday or event",
    "onthisday": "On this day (photo from a year ago)",
    "health": "Health (heart, for now)",
}
# Anton, 2026-12-17 (round 5): no photo card; the clock card is wide (top left and middle), the bottom middle is
# split into two half cards (notes + health). docs/DESIGN.md.
DEFAULT_LAYOUT = ["clock", "agenda", "weather", "notes", "health", "month"]
SLOTS = 6
SLOT_NAMES = ["Top left (wide)", "Top right", "Bottom left", "Bottom middle, left half",
              "Bottom middle, right half", "Bottom right"]


def layout(conn: sqlite3.Connection) -> list[str]:
    try:
        raw = json.loads(settings.get_all(conn)["family_layout"] or "[]")
    except ValueError:
        raw = []
    if len(raw) == 7:          # saved before round 5: drop the old photo slot (top left)
        raw = raw[1:]
    out = [w if w in WIDGETS else DEFAULT_LAYOUT[i] for i, w in enumerate(raw[:SLOTS])]
    return out + DEFAULT_LAYOUT[len(out):]


def set_layout(conn, keys: list[str]) -> None:
    clean = [k if k in WIDGETS else DEFAULT_LAYOUT[i] for i, k in enumerate(keys[:SLOTS])]
    settings.put(conn, family_layout=json.dumps(clean + DEFAULT_LAYOUT[len(clean):]))


def _thanksgiving(y: int) -> date:
    d = date(y, 11, 1)
    return d + timedelta(days=(3 - d.weekday()) % 7 + 21)


def _nth_sunday(y: int, m: int, n: int) -> date:
    d = date(y, m, 1)
    return d + timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))


def holidays(y: int) -> list[tuple[date, str]]:
    return [(date(y, 1, 1), "New Year's Day"), (date(y, 2, 14), "Valentine's Day"),
            (_nth_sunday(y, 5, 2), "Mother's Day"), (_nth_sunday(y, 6, 3), "Father's Day"),
            (date(y, 7, 4), "Independence Day"), (date(y, 10, 31), "Halloween"),
            (_thanksgiving(y), "Thanksgiving"), (date(y, 12, 24), "Christmas Eve"),
            (date(y, 12, 25), "Christmas"), (date(y, 12, 31), "New Year's Eve")]


def countdown(conn, today: date) -> dict | None:
    """The sooner of: the next holiday, or the next all-day calendar event within 60 days."""
    cands = [(d, n) for y in (today.year, today.year + 1) for d, n in holidays(y) if d > today]
    for e in calendar.agenda(conn, today + timedelta(days=1), 60):
        if e["all_day"]:
            cands.append((e["day"], e["title"]))
            break
    if not cands:
        return None
    d, name = min(cands)
    return {"days": (d - today).days, "label": name}


def on_this_day(conn, today: date):
    """A photo uploaded about a year ago (±3 days), if there is one."""
    lo = (today - timedelta(days=368)).isoformat()
    hi = (today - timedelta(days=362)).isoformat()
    row = conn.execute("SELECT filename, fit FROM photos WHERE substr(created_at, 1, 10) BETWEEN ? AND ? "
                       "ORDER BY random() LIMIT 1", (lo, hi)).fetchone()
    return row


def context(conn, today: date | None = None) -> dict:
    today = today or date.today()
    keys = layout(conn)
    ctx: dict = {"slots": keys, "today": today.isoformat()}
    need = set(keys)
    if "agenda" in need:
        ctx["events"] = calendar.agenda(conn, today, 7)[:7]
    if "month" in need:
        ctx.update(calendar.month_view(conn, today))
    if "list" in need:
        ls = lists.all_lists(conn, display_only=True)
        ctx["list"] = ls[0] if ls else None
    if "notes" in need:
        ctx["notes"] = notes.active(conn)[:6]
        ctx["note_colors"] = notes.COLORS
        ctx["note_lists"] = lists.all_lists(conn, display_only=True)[:4]
    if "reminders" in need:
        ctx["open"] = tasks.open_tasks(conn, today.isoformat())[:6]
    if "weather" in need:
        ctx["weather"] = weather.current(conn)
        ctx["units"] = settings.get_all(conn)["units"]
    if "countdown" in need:
        ctx["countdown"] = countdown(conn, today)
    if "onthisday" in need:
        ctx["onthisday"] = on_this_day(conn, today)
        if not ctx["onthisday"]:
            pics = photos.for_screen(conn, "background")
            ctx["photo"] = random.choice(pics) if pics else None
    return ctx
