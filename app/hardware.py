"""Hardware and system status, behind one small interface.

Two implementations:

* ``DeviceHardware`` reads the real machine (the Pi). It is **read-only**: it
  reads ``/proc`` and ``/sys`` and never runs commands, changes the network,
  or powers anything off. Values it cannot read are ``None`` ("unknown"),
  never guessed.
* ``SimulatedHardware`` keeps an in-memory state for development. Every
  reading it returns carries ``"source": "simulated"``. Its "actions"
  (Wi-Fi connect, reboot, shutdown, brightness) only change that in-memory
  state; nothing touches the workstation.

Nothing in the production display uses this yet; it exists so later
features (health page, Wi-Fi settings, night mode) have a seam to test
against. See docs/DEVELOPMENT.md.
"""
from __future__ import annotations

import copy
import shutil
import time
from pathlib import Path
from typing import Any, Protocol

DEFAULT_SIM_STATE: dict[str, Any] = {
    "cpu_temp_c": 48.5,
    "memory_total_mb": 904,
    "memory_used_mb": 526,  # measured on the Pi with kiosk running, 2026-12-16
    "storage_total_gb": 116.0,
    "storage_free_gb": 108.0,
    "uptime_s": 3 * 3600,
    "wifi": {"connected": True, "ssid": "SimulatedHome", "signal_pct": 72},
    "wifi_networks": [
        {"ssid": "SimulatedHome", "signal_pct": 72, "secure": True},
        {"ssid": "SimulatedNeighbour", "signal_pct": 35, "secure": True},
        {"ssid": "SimulatedCafeOpen", "signal_pct": 20, "secure": False},
    ],
    "wifi_next_connect_fails": False,
    "internet": True,
    "tailscale": {"connected": True},
    "display": {"power": "on", "brightness_pct": 100, "orientation": "landscape"},
    "power": "running",  # running | rebooting | shut_down
    "sensors": {"motion": None},  # None = sensor not fitted
    "capabilities": {
        "touch": True,
        "brightness_control": False,  # the HDMI panel has no software brightness
        "wifi": True,
        "tailscale": True,
        "motion_sensor": False,
    },
}

# Keys a developer may change from the simulator (nested dicts merge).
SETTABLE = set(DEFAULT_SIM_STATE) - {"power"}


class Hardware(Protocol):
    def status(self) -> dict[str, Any]: ...


class SimulatedHardware:
    """In-memory hardware for development. Never touches the real machine."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._state = copy.deepcopy(DEFAULT_SIM_STATE)
        self._started = time.monotonic()

    def status(self) -> dict[str, Any]:
        s = copy.deepcopy(self._state)
        s["uptime_s"] = int(s["uptime_s"] + time.monotonic() - self._started)
        s["source"] = "simulated"
        return s

    def update(self, changes: dict[str, Any]) -> dict[str, Any]:
        unknown = set(changes) - SETTABLE
        if unknown:
            raise ValueError(f"not settable: {', '.join(sorted(unknown))}")
        for key, value in changes.items():
            current = self._state[key]
            if isinstance(current, dict) and isinstance(value, dict):
                bad = set(value) - set(current)
                if bad:
                    raise ValueError(f"unknown {key} fields: {', '.join(sorted(bad))}")
                current.update(value)
            else:
                self._state[key] = value
        if not self._state["wifi"]["connected"]:
            self._state["internet"] = False
            self._state["tailscale"]["connected"] = False
        return self.status()

    # --- simulated actions -------------------------------------------------
    def wifi_connect(self, ssid: str, password: str = "") -> dict[str, Any]:
        known = {n["ssid"]: n for n in self._state["wifi_networks"]}
        net = known.get(ssid)
        if net is None:
            return {"ok": False, "error": "network not found", "source": "simulated"}
        if self._state["wifi_next_connect_fails"] or (net["secure"] and not password):
            self._state["wifi_next_connect_fails"] = False
            return {"ok": False, "error": "authentication failed", "source": "simulated"}
        self._state["wifi"] = {"connected": True, "ssid": ssid, "signal_pct": net["signal_pct"]}
        self._state["internet"] = True
        return {"ok": True, "source": "simulated"}

    def power_action(self, action: str) -> dict[str, Any]:
        """Pretend to reboot or shut down. Only the in-memory state changes."""
        if action == "reboot":
            self._state["power"] = "rebooting"
            self._started = time.monotonic()
            self._state["uptime_s"] = 0
        elif action == "shutdown":
            self._state["power"] = "shut_down"
            self._state["display"]["power"] = "off"
        elif action == "power_on":
            self._state["power"] = "running"
            self._state["display"]["power"] = "on"
        else:
            raise ValueError(f"unknown power action: {action}")
        return self.status()


class DeviceHardware:
    """Read-only readings from the real device. Unknown values are None."""

    def __init__(self, data_dir: str | Path = "/var/lib/family-dashboard") -> None:
        self.data_dir = Path(data_dir)

    @staticmethod
    def _read(path: str) -> str | None:
        try:
            return Path(path).read_text()
        except OSError:
            return None

    def _cpu_temp(self) -> float | None:
        raw = self._read("/sys/class/thermal/thermal_zone0/temp")
        return round(int(raw) / 1000, 1) if raw and raw.strip().isdigit() else None

    def _memory(self) -> tuple[int | None, int | None]:
        raw = self._read("/proc/meminfo")
        if not raw:
            return None, None
        info = {}
        for line in raw.splitlines():
            key, _, rest = line.partition(":")
            if rest.split():
                info[key] = int(rest.split()[0])  # kB
        total, avail = info.get("MemTotal"), info.get("MemAvailable")
        if total is None or avail is None:
            return None, None
        return total // 1024, (total - avail) // 1024

    def _uptime(self) -> int | None:
        raw = self._read("/proc/uptime")
        return int(float(raw.split()[0])) if raw else None

    def _wifi(self) -> dict[str, Any] | None:
        raw = self._read("/proc/net/wireless")
        if raw is None:
            return None
        lines = raw.splitlines()[2:]  # two header lines; one line per interface
        if not lines:
            return {"connected": False, "ssid": None, "signal_pct": None}
        quality = float(lines[0].split()[2].rstrip("."))
        return {"connected": quality > 0, "ssid": None, "signal_pct": round(quality / 70 * 100)}

    def status(self) -> dict[str, Any]:
        total_mb, used_mb = self._memory()
        disk_path = self.data_dir if self.data_dir.exists() else Path("/")
        try:
            du = shutil.disk_usage(disk_path)
            storage_total, storage_free = round(du.total / 1e9, 1), round(du.free / 1e9, 1)
        except OSError:
            storage_total = storage_free = None
        return {
            "source": "device",
            "cpu_temp_c": self._cpu_temp(),
            "memory_total_mb": total_mb,
            "memory_used_mb": used_mb,
            "storage_total_gb": storage_total,
            "storage_free_gb": storage_free,
            "uptime_s": self._uptime(),
            "wifi": self._wifi(),
            # Not measured yet: no probing, no subprocesses. Add deliberately.
            "internet": None,
            "tailscale": None,
            "display": None,
            "power": "running",
            "sensors": None,
            "capabilities": None,
        }
