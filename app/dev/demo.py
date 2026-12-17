"""Demo data for the development environment: fictional people, reminders, events, photos, weather.

Written through the production modules (app.tasks, app.calendar, app.photos, app.weather), so it
exercises the same code the Pi runs. Development only: refuses any database outside the dev data
folder or the system temp folder, so demo accounts can never end up in a real household database.
"""
from __future__ import annotations

import io
import math
import random
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from app import auth, calendar, db, photos, settings, tasks, weather

ROOT = Path(__file__).resolve().parents[2]
DEV_DATA = ROOT / ".devdata"
DEMO_PASSWORD = "demo-dev-only"          # local throwaway data; documented in docs/DEVELOPMENT.md
# Fictional household. Never real names (CLAUDE.md: no family names in Git).
PEOPLE = [("Alex", "family", "#c2410c"), ("Sam", "family", "#0f766e"), ("Robin", "family", "#7c3aed"),
          ("Admin", "admin", "#4f8cc9")]


class NotADevDatabase(RuntimeError):
    pass


def check_dev_db() -> Path:
    """The database must live in .devdata/ or the temp folder. Anything else is refused."""
    path = Path(db.db_path()).resolve()
    allowed = [DEV_DATA.resolve(), Path(tempfile.gettempdir()).resolve()]
    if not any(path.is_relative_to(a) for a in allowed):
        raise NotADevDatabase(f"Refusing to write demo data to {path}: not a development database. "
                              f"Set DASHBOARD_DB to a file under {DEV_DATA}.")
    return path


def _photo(seed: int, w: int = 1600, h: int = 1000) -> bytes:
    """An abstract 'landscape' drawn with Pillow: sky gradient, sun, layered hills. No real photos."""
    from PIL import Image, ImageDraw, ImageFilter

    rnd = random.Random(seed)
    palettes = [((250, 196, 140), (92, 120, 170), [(60, 90, 70), (40, 64, 52), (28, 44, 38)]),
                ((255, 222, 173), (230, 120, 90), [(120, 80, 90), (84, 56, 72), (52, 36, 52)]),
                ((190, 220, 240), (110, 160, 210), [(90, 140, 110), (60, 110, 90), (40, 80, 70)]),
                ((40, 50, 90), (230, 150, 120), [(50, 50, 80), (34, 34, 60), (20, 20, 40)]),
                ((240, 240, 230), (160, 190, 200), [(180, 170, 150), (140, 130, 115), (100, 92, 80)])]
    top, bottom, hills = palettes[seed % len(palettes)]
    im = Image.new("RGB", (w, h))
    px = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        px.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    sx, sy, r = rnd.randint(w // 5, 4 * w // 5), rnd.randint(h // 6, h // 2), rnd.randint(50, 110)
    px.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 240, 210))
    for i, col in enumerate(hills):
        base = h * (0.55 + 0.13 * i)
        amp, freq, phase = h * 0.08, rnd.uniform(1.2, 2.6), rnd.uniform(0, 6.3)
        pts = [(x, base - amp * math.sin(freq * x / w * math.pi * 2 + phase)) for x in range(0, w + 20, 20)]
        px.polygon(pts + [(w, h), (0, h)], fill=col)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def _clear(conn) -> None:
    for table in ("audit_log", "sessions", "notes", "list_items", "lists", "messages", "tasks", "events", "calendar_cache", "calendar_sync", "photos",
                  "settings", "weather_cache", "users"):
        conn.execute(f"DELETE FROM {table}")
    for folder in (photos.photo_dir(), photos.thumb_dir()):
        shutil.rmtree(folder, ignore_errors=True)


def seed(with_photos: bool = True) -> dict:
    """Replace everything in the dev database with a representative household."""
    check_dev_db()
    db.migrate()
    today = date.today()
    d = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    with db.get_conn() as conn:
        _clear(conn)
        ids = {}
        pw = auth.hash_password(DEMO_PASSWORD)
        for name, role, color in PEOPLE:
            ids[name] = conn.execute("INSERT INTO users (name, role, color, password_hash) VALUES (?, ?, ?, ?)",
                                     (name, role, color, pw)).lastrowid
        a, s, r = ids["Alex"], ids["Sam"], ids["Robin"]
        T = tasks.create
        T(conn, "Take the bins out", "", d(1), s, a, repeat="weekly", due_time="19:00")  # tomorrow: no surprise pop-up
        T(conn, "Call the plumber about the kitchen tap", "Number is on the fridge.", d(0), a, a, important=True)
        T(conn, "Buy milk, bread and eggs", "", d(0), None, s)
        T(conn, "Water the plants", "", d(0), r, a, repeat="daily")
        T(conn, "Pick up the dry cleaning", "", d(-1), s, s)
        T(conn, "Book the car service", "Garage closes at 5.", d(1), a, s, show_from=1)
        T(conn, "Pay the electricity bill", "", d(3), None, a, show_from=None)
        T(conn, "Pack swimming kit", "", d(2), r, a, repeat="weekly", show_from=3)
        T(conn, "Renew library books", "", d(6), r, s, show_from=7)
        T(conn, "Return the parcel at the post office", "", None, None, a)
        done = T(conn, "Feed the cat", "", d(0), None, s)
        tasks.toggle(conn, done, s)
        E = calendar.create
        E(conn, "School concert", d(0) + "T18:30", d(0) + "T20:00", False, r, a)
        E(conn, "Dentist", d(1) + "T09:30", None, False, a, a)
        E(conn, "Grandma visits", d(2), None, True, None, s)
        E(conn, "Football practice", d(2) + "T16:00", d(2) + "T17:30", False, r, s)
        E(conn, "Book club", d(4) + "T19:30", None, False, s, s)
        E(conn, "Recycling collection", d(5), None, True, None, a)
        conn.execute("INSERT INTO calendar_sync (source, label, color, last_ok_at) VALUES "
                     "('GOOGLE_ICAL_URL_1', 'Work (demo iCal)', '#1d4ed8', ?)", (tasks.now_utc(),))
        for uid, title, start, end, allday in [
                ("demo-1", "Team planning", d(1) + "T14:00", d(1) + "T15:00", 0),
                ("demo-2", "Half-term holiday", d(7), None, 1),
                ("demo-3", "Parents' evening", d(3) + "T17:00", d(3) + "T18:00", 0)]:
            conn.execute("INSERT INTO calendar_cache (source, uid, title, starts_at, ends_at, all_day) "
                         "VALUES ('GOOGLE_ICAL_URL_1', ?, ?, ?, ?, ?)", (uid, title, start, end, allday))
        # Notes, lists and messages so every mode has something to show.
        from app import lists, messages, notes
        for body, color, who in [("Dinner at 7 on Sunday", "yellow", a), ("Wi-Fi: see the router sticker", "blue", s),
                                 ("Dentist moved to Friday", "pink", r), ("Buy birthday card for Grandma", "green", a)]:
            notes.create(conn, body, color, who)
        groceries = lists.create_list(conn, "Groceries", "shopping", "sage")
        for item in ["Milk", "Apples", "Coffee", "Bread"]:
            lists.add_item(conn, groceries, item)
        messages.create(conn, "Running late, back by 8", "banner", "24", s, "Sam")
        messages.create(conn, "Don't forget the school concert tonight!", "banner", "24", a, "Alex")
        conn.execute("UPDATE messages SET dismissed = 1")   # in Messages mode, not as a banner over every screen
        # Night mode off so reviews aren't dimmed unexpectedly; the studio can force it on.
        settings.put(conn, night_enabled="0", night_start="22:00", night_end="06:30",
                     weather_place="Springfield (demo)", weather_lat="0", weather_lon="0",
                     units="F", photo_minutes="1", night_dim="82")
        weather.store(conn, {"temp": 58, "code": 2, "high": 63, "low": 47, "rain": 40}, None)
        n_photos = 0
        if with_photos:
            for i in range(5):
                pid = photos.save(conn, _photo(i), a)
                if i % 2:
                    photos.set_fit(conn, pid, "fill")
                n_photos += 1
    return {"people": [p[0] for p in PEOPLE], "photos": n_photos, "password": DEMO_PASSWORD}


def is_empty() -> bool:
    with db.get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


# ---------- review states (the studio's "Show" controls) ----------

def _hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def apply_state(name: str) -> dict:
    """Force a display state for review, independent of the clock. Returns a short description."""
    check_dev_db()
    now = datetime.now()
    with db.get_conn() as conn:
        if name == "night-on":
            settings.put(conn, night_enabled="1", night_start=_hhmm(now - timedelta(hours=1)),
                         night_end=_hhmm(now + timedelta(hours=2)))
            return {"state": name, "note": "Night mode forced on for the next 2 hours. Tap the screen to wake it."}
        if name == "night-off":
            settings.put(conn, night_enabled="0")
            return {"state": name}
        if name == "alert":
            uid = conn.execute("SELECT id FROM users WHERE name = 'Alex'").fetchone()
            tasks.create(conn, "Take your medicine", "With breakfast.", now.date().isoformat(),
                         uid["id"] if uid else None, None, due_time=_hhmm(now - timedelta(minutes=1)), important=True)
            return {"state": name, "note": "A timed reminder is due now; the pop-up shows within 20 s."}
        if name == "alerts-clear":
            for t in tasks.alerts(conn):
                tasks.toggle(conn, t["id"], None)
            return {"state": name}
        if name == "photos-off":
            for p in photos.all_photos(conn):
                photos.delete(conn, p["id"])
            return {"state": name, "note": "Plain background (no photos). Reload the screen to see it at once."}
        if name == "weather-off":
            weather.clear(conn)
            return {"state": name}
        if name == "weather-on":
            weather.store(conn, {"temp": 58, "code": 2, "high": 63, "low": 47, "rain": 40}, None)
            return {"state": name}
        if name == "empty":
            conn.execute("UPDATE tasks SET deleted_at = ? WHERE deleted_at IS NULL", (tasks.now_utc(),))
            conn.execute("UPDATE events SET deleted_at = ? WHERE deleted_at IS NULL", (tasks.now_utc(),))
            conn.execute("DELETE FROM calendar_cache")
            return {"state": name, "note": "No reminders or events: the empty states."}
        if name == "busy":
            for i in range(12):
                tasks.create(conn, f"Extra reminder {i + 1} with a longer title to test wrapping", "",
                             date.today().isoformat(), None, None)
            return {"state": name, "note": "12 extra reminders: overflow on the 1024 × 600 screen."}
    raise KeyError(name)


STATES = {
    "night-on": "Night mode on", "night-off": "Night mode off", "alert": "Timed reminder pop-up",
    "alerts-clear": "Dismiss pop-ups", "photos-off": "No photos", "weather-on": "Weather on",
    "weather-off": "Weather off", "empty": "Empty (no reminders, events)", "busy": "Busy (many reminders)",
}


def login_token(name: str) -> str:
    """A real session for a demo user, so the phone preview opens signed in."""
    check_dev_db()
    with db.get_conn() as conn:
        row = conn.execute("SELECT id FROM users WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise KeyError(name)
        return auth.create_session(conn, row["id"])

