"""Household settings stored in SQLite (not in Git: the weather place is personal)."""
import re
import sqlite3
from datetime import time

DEFAULTS = {
    "theme": "black",            # background colour preset (THEMES; docs/DESIGN.md)
    "night_enabled": "1",
    "night_start": "22:00",
    "night_end": "06:30",
    "weather_place": "",     # e.g. "Brooklyn, New York, United States"
    "weather_lat": "",
    "weather_lon": "",
    "units": "F",            # F or C
    "photo_minutes": "5",    # how often the wallpaper changes
    "night_dim": "82",       # night-mode darkness in % (60 = dim, 95 = nearly off)
    "screen_mode": "dashboard",  # see app/modes.py
    "mode_set_at": "0",
    "family_layout": "",         # JSON list of 6 widget keys (app/widgets.py)
    "album_background": "",      # comma-separated photo ids, max 5 (empty = all photos rotate)
    "clock_timer_end": "",       # clock mode timer: unix time it ends (app/clocktools.py)
    "clock_timer_total": "",
    "clock_sw_start": "",        # stopwatch: unix time it was started (empty = paused/stopped)
    "clock_sw_acc": "",          # stopwatch: seconds counted before the last pause
    "theater_style": "slideshow",  # Theater: "static" (one photo) or "slideshow" (album_theater, photo_minutes)
    "dock": "auto",              # dock on the wall screen: auto (hidden in theater), show, hide (app/modes.py)
    "album_theater": "",         # comma-separated photo ids for photo mode, max 5 (empty = all photos)          # unix time a full-screen mode was chosen (auto-return after 30 min)
}
PHOTO_MINUTES = {"0.5": "Every 30 seconds", "1": "Every minute", "5": "Every 5 minutes", "15": "Every 15 minutes",
                 "60": "Every hour", "1440": "Once a day"}
THEATER_INTERVALS = {"0.5": "30 sec", "1": "1 min", "5": "5 min"}   # Anton, 2026-12-17
# Background presets (Anton, 2026-12-17): all dark enough for white text, the red accent and person colours.
# key: (label, page background, card)
THEMES = {"black": ("Black", "#000000", "#121212"), "charcoal": ("Charcoal", "#1c1c1e", "#2a2a2d"),
          "slate": ("Slate", "#101722", "#1b2534"), "forest": ("Forest", "#0d1913", "#182a20"),
          "espresso": ("Espresso", "#1a120c", "#2a1f17")}
NIGHT_DIM = {"60": "A little dim", "82": "Dim", "95": "Nearly off"}
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def get_all(conn: sqlite3.Connection) -> dict[str, str]:
    out = dict(DEFAULTS)
    out.update({r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")})
    return out


def put(conn: sqlite3.Connection, **values: str) -> None:
    for k, v in values.items():
        if k not in DEFAULTS:
            raise KeyError(k)
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (k, str(v)))


def valid_hhmm(value: str) -> str | None:
    return value if value and _HHMM.match(value) else None


def is_night(s: dict[str, str], now: time) -> bool:
    if s.get("night_enabled") != "1":
        return False
    start, end = time.fromisoformat(s["night_start"]), time.fromisoformat(s["night_end"])
    if start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end      # crosses midnight (the usual case)
