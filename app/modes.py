"""Full-screen modes for the wall screen. Switched by admins (Anton, Zach) from the admin page.
Specs for each mode: docs/MODES.md. A mode marked ready=False shows a simple placeholder screen."""

MODES = {
    "dashboard": {"label": "Home", "hint": "Six family cards you choose: clock, photo, calendar, lists...", "ready": True},
    "photo":     {"label": "Theater", "hint": "One photo or a slideshow across the whole screen", "ready": True},
    "clock":     {"label": "Clock", "hint": "Big time, analog clock, or world times", "ready": True},
    "calendar":  {"label": "Calendar", "hint": "This month, full screen", "ready": True},
    "notes":     {"label": "Notes & lists", "hint": "Sticky notes and shared lists", "ready": True},
    "reminders": {"label": "Reminders", "hint": "Today's reminders, full screen", "ready": True},
    "messages":  {"label": "Messages", "hint": "Recent family messages, full screen", "ready": True},
    "health":    {"label": "Health", "hint": "Steps, heart rate, strain (placeholders for now)", "ready": False},
}
DEFAULT = "dashboard"
# The dock along the bottom of the wall screen (docs/DESIGN.md): Home first, then the full-screen modes.
DOCK = ["dashboard", "photo", "clock", "reminders", "notes", "messages", "calendar", "health"]
DOCK_LABELS = {"dashboard": "Home", "photo": "Theater", "notes": "Notes"}
DOCK_SETTINGS = {"auto": "Show, but hide in Theater", "show": "Always show", "hide": "Hide (tap the bottom edge to show)"}


def dock_visible(setting: str, mode: str) -> bool:
    if mode == "dashboard":   # Home's tiles are the buttons (Anton, 2026-12-17), so Home has no dock
        return False
    if setting == "hide":
        return False
    if setting == "show":
        return True
    return mode != "photo"
RETURN_AFTER = 30 * 60  # seconds a full-screen mode stays before the screen goes back to the dashboard


def valid(mode: str | None) -> str:
    # "family" was the 6-card screen before it became Home (2026-12-17); old schedules land on Home.
    return mode if mode in MODES else DEFAULT


def current(conn, now: float | None = None) -> str:
    """The mode to show now: a mode picked on a phone holds for RETURN_AFTER, then the active schedule
    (app/schedules.py) decides, and outside every schedule it's the dashboard."""
    import time
    from app import schedules, settings
    cfg = settings.get_all(conn)
    try:
        set_at = float(cfg["mode_set_at"])
    except ValueError:
        set_at = 0.0
    t = now if now is not None else time.time()
    picked = valid(cfg["screen_mode"])
    if t - set_at < RETURN_AFTER:
        return picked
    from datetime import datetime
    scheduled = schedules.active_mode(conn, datetime.fromtimestamp(t))
    mode = valid(scheduled) if scheduled else DEFAULT
    if picked != mode:
        settings.put(conn, screen_mode=mode)
    return mode


def set_mode(conn, mode: str, now: float | None = None) -> str:
    import time
    from app import settings
    mode = valid(mode)
    settings.put(conn, screen_mode=mode, mode_set_at=str(int(now if now is not None else time.time())))
    return mode
