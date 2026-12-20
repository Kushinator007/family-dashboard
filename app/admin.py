"""Admin status: gathers what scripts/health.sh shows, without needing root.

The service user `dashboard` is in the `systemd-journal` group (read logs) and `video` group
(vcgencmd for power/throttling). Every command has a short timeout; a failure shows as "unknown".
"""
import os
import platform
import shutil
import subprocess
from pathlib import Path

UNITS = ["family-dashboard", "caddy", "tailscaled", "family-dashboard-calsync.timer",
         "family-dashboard-backup.timer", "family-dashboard-weather.timer"]
BACKUP_DIR = Path("/var/backups/family-dashboard")
LOGS = {
    "app": ["journalctl", "-u", "family-dashboard", "-n", "60", "--no-pager", "-o", "short-iso"],
    "kiosk": ["journalctl", "-t", "kiosk", "-n", "40", "--no-pager", "-o", "short-iso"],
    "chromium": ["journalctl", "-t", "chromium", "-n", "40", "--no-pager", "-o", "short-iso"],
    "calendar": ["journalctl", "-u", "family-dashboard-calsync", "-n", "20", "--no-pager", "-o", "short-iso"],
    "weather": ["journalctl", "-u", "family-dashboard-weather", "-n", "20", "--no-pager", "-o", "short-iso"],
    "backup": ["journalctl", "-u", "family-dashboard-backup", "-n", "20", "--no-pager", "-o", "short-iso"],
}


def run(cmd: list[str], timeout: float = 5) -> str | None:
    if shutil.which(cmd[0]) is None:
        return None
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (out.stdout or out.stderr).strip()


def services() -> list[tuple[str, str]]:
    return [(u, run(["systemctl", "is-active", u]) or "unknown") for u in UNITS]


def throttled() -> str | None:
    out = run(["vcgencmd", "get_throttled"])
    return out.split("=", 1)[1] if out and "=" in out else None


def power_state(flags: str | None) -> str | None:
    """Reads vcgencmd's throttle flags: "ok", "now" (under-voltage/throttling right now, bits 0-3) or
    "earlier" (happened since boot, bits 16-19; a short dip at power-on is common)."""
    if not flags:
        return None
    try:
        v = int(flags, 16)
    except ValueError:
        return None
    if v & 0xF:
        return "now"
    return "earlier" if v & 0xF0000 else "ok"


def temperature() -> float | None:
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except (OSError, ValueError):
        return None


def memory() -> dict | None:
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) // 1024
        return {"total": info["MemTotal"], "available": info["MemAvailable"],
                "swap_used": info["SwapTotal"] - info["SwapFree"]}
    except (OSError, KeyError, ValueError):
        return None


def disk() -> dict:
    u = shutil.disk_usage("/")
    return {"used_gb": round(u.used / 1e9, 1), "total_gb": round(u.total / 1e9, 1),
            "percent": round(100 * u.used / u.total)}


def uptime() -> str | None:
    try:
        secs = int(float(Path("/proc/uptime").read_text().split()[0]))
    except (OSError, ValueError):
        return None
    d, rem = divmod(secs, 86400)
    return f"{d}d {rem // 3600}h" if d else f"{rem // 3600}h {rem % 3600 // 60}m"


def last_backup() -> str | None:
    try:
        files = sorted(BACKUP_DIR.glob("dashboard-*.db"))
    except OSError:
        return None
    return files[-1].name if files else None


def wifi() -> str | None:
    return run(["iwgetid", "-r"]) or None


def log(name: str) -> str:
    cmd = LOGS.get(name)
    if cmd is None:
        return ""
    return run(cmd, timeout=8) or "(no access to this log)"


def code_version() -> str | None:
    repo = str(Path(__file__).resolve().parent.parent)
    return run(["git", "-c", f"safe.directory={repo}", "-C", repo, "log", "-1", "--format=%h %cs %s"])


def summary() -> dict:
    t = throttled()
    return {
        "services": services(), "throttled": t, "power": power_state(t),
        "power_ok": (power_state(t) != "now") if t else None,
        "temp": temperature(), "memory": memory(), "disk": disk(), "uptime": uptime(),
        "last_backup": last_backup(), "wifi": wifi(), "code": code_version(),
        "hostname": platform.node(),   # same as os.uname().nodename on Linux; also works on Windows
    }
