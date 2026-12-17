"""Full-screen modes for the wall screen. Switched by admins (Anton, Zach) from the admin page.
Specs for each mode: docs/MODES.md. A mode marked ready=False shows a simple placeholder screen."""

MODES = {
    "dashboard": {"label": "Dashboard", "hint": "Clock, weather, events and reminders (the usual screen)", "ready": True},
    "photo":     {"label": "Photos", "hint": "Full-screen slideshow", "ready": False},
    "clock":     {"label": "Clock", "hint": "Large analog and digital clock", "ready": False},
    "calendar":  {"label": "Calendar", "hint": "This month, full screen", "ready": False},
    "notes":     {"label": "Notes", "hint": "Sticky notes", "ready": False},
    "health":    {"label": "Health", "hint": "Steps, heart rate, strain (placeholders for now)", "ready": False},
}
DEFAULT = "dashboard"


def valid(mode: str | None) -> str:
    return mode if mode in MODES else DEFAULT
