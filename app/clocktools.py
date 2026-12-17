"""Clock mode extras (docs/DESIGN.md): world clocks, a countdown timer and a stopwatch.
The timer and stopwatch live in settings so the screen and every phone see the same one."""
import time

from app import settings

CITIES = [("Milan", "Europe/Rome"), ("Pittsburgh", "America/New_York"), ("St Petersburg", "Europe/Moscow"),
          ("Ericeira", "Europe/Lisbon"), ("Okinawa", "Asia/Tokyo")]   # last two added by Anton, 2026-12-17
TIMER_MINUTES = [1, 3, 5, 10, 15, 30, 60]
ACTIONS = {"timer", "timer-cancel", "sw-start", "sw-pause", "sw-reset"}


def state(conn, now: float | None = None) -> dict:
    s = settings.get_all(conn)
    t = now if now is not None else time.time()

    def num(key: str) -> float:
        try:
            return float(s[key] or 0)
        except ValueError:
            return 0.0

    end, start, acc = num("clock_timer_end"), num("clock_sw_start"), num("clock_sw_acc")
    return {"now": t,
            "timer_end": end or None, "timer_total": num("clock_timer_total"),
            "timer_left": max(0.0, end - t) if end else None,
            "sw_running": bool(start), "sw_elapsed": acc + (t - start if start else 0.0)}


def act(conn, action: str, minutes: str = "", now: float | None = None) -> dict:
    t = now if now is not None else time.time()
    st = state(conn, t)
    if action == "timer" and minutes.isdigit() and 0 < int(minutes) <= 180:
        settings.put(conn, clock_timer_end=repr(t + int(minutes) * 60), clock_timer_total=str(int(minutes) * 60))
    elif action == "timer-cancel":
        settings.put(conn, clock_timer_end="", clock_timer_total="")
    elif action == "sw-start" and not st["sw_running"]:
        settings.put(conn, clock_sw_start=f"{t:.2f}")
    elif action == "sw-pause" and st["sw_running"]:
        settings.put(conn, clock_sw_start="", clock_sw_acc=f"{st['sw_elapsed']:.2f}")
    elif action == "sw-reset":
        settings.put(conn, clock_sw_start="", clock_sw_acc="")
    return state(conn, t)
