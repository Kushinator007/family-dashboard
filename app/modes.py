"""Full-screen modes for the wall screen. Switched by admins (Anton, Zach) from the admin page.
Specs for each mode: docs/MODES.md. A mode marked ready=False shows a simple placeholder screen."""

MODES = {
    "dashboard": {"label": "Dashboard", "hint": "Clock, weather, events and reminders (the usual screen)", "ready": True},
    "photo":     {"label": "Photos", "hint": "Theater album, full screen", "ready": True},
    "clock":     {"label": "Clock", "hint": "Large analog and digital clock", "ready": True},
    "calendar":  {"label": "Calendar", "hint": "This month, full screen", "ready": True},
    "notes":     {"label": "Notes", "hint": "Noticeboard of sticky notes", "ready": True},
    "health":    {"label": "Health", "hint": "Steps, heart rate, strain (placeholders for now)", "ready": False},
}
DEFAULT = "dashboard"
RETURN_AFTER = 30 * 60  # seconds a full-screen mode stays before the screen goes back to the dashboard


def valid(mode: str | None) -> str:
    return mode if mode in MODES else DEFAULT


def current(conn, now: float | None = None) -> str:
    """The mode to show now. Full-screen modes fall back to the dashboard after RETURN_AFTER."""
    import time
    from app import settings
    cfg = settings.get_all(conn)
    mode = valid(cfg["screen_mode"])
    if mode != DEFAULT:
        try:
            set_at = float(cfg["mode_set_at"])
        except ValueError:
            set_at = 0.0
        if (now if now is not None else time.time()) - set_at >= RETURN_AFTER:
            settings.put(conn, screen_mode=DEFAULT)
            mode = DEFAULT
    return mode


def set_mode(conn, mode: str, now: float | None = None) -> str:
    import time
    from app import settings
    mode = valid(mode)
    settings.put(conn, screen_mode=mode, mode_set_at=str(int(now if now is not None else time.time())))
    return mode
