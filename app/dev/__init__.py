"""Development-only routes: landing page, touchscreen simulator, phone preview,
interface gallery and the simulated-hardware API.

Mounted by app.main only when FAMILY_DASHBOARD_DEV=1. Never enabled on the Pi.
Every page here wraps the *real* app routes in iframes; nothing here is a
second copy of the interface.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.dev import reference
from app.hardware import SimulatedHardware

DEV_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=DEV_DIR / "templates")

DISPLAY_PRESETS = [
    {"label": "800 × 480", "w": 800, "h": 480},
    {"label": "1024 × 600 (current Pi panel)", "w": 1024, "h": 600},
    {"label": "1280 × 720", "w": 1280, "h": 720},
    {"label": "1920 × 1080", "w": 1920, "h": 1080},
]
PHONE_PRESETS = [
    {"label": "iPhone (390 × 844)", "w": 390, "h": 844},
    {"label": "Android (412 × 915)", "w": 412, "h": 915},
    {"label": "Tablet (820 × 1180)", "w": 820, "h": 1180},
    {"label": "Desktop (1280 × 800)", "w": 1280, "h": 800},
]

# Everything the gallery can show. "url" entries are real routes; entries
# without one are listed so the gap is visible, not faked.
GALLERY = [
    {"group": "Display (kiosk)", "title": "Clock + date", "url": "/display", "w": 1024, "h": 600},
    {"group": "Display (kiosk)", "title": "Clock + date, 800 × 480", "url": "/display", "w": 800, "h": 480},
    {"group": "Display (kiosk)", "title": "Clock + date, 1920 × 1080", "url": "/display", "w": 1920, "h": 1080},
    {"group": "Display (kiosk)", "title": "Clock + date, portrait", "url": "/display", "w": 600, "h": 1024},
    {"group": "Display (kiosk)", "title": "Photo slideshow", "missing": "Not implemented (no milestone yet; wallpaper is M2)"},
    {"group": "Display (kiosk)", "title": "Calendar", "missing": "Not implemented (Milestone 3)"},
    {"group": "Display (kiosk)", "title": "Reminders / checklist", "missing": "Not implemented (Milestone 2)"},
    {"group": "Display (kiosk)", "title": "Night mode, themes", "missing": "Not implemented (not on roadmap)"},
    {"group": "Phone (family view)", "title": "Family view at /", "url": "/", "w": 390, "h": 844,
     "note": "Today / redirects to /display: the family view is Milestone 2."},
    {"group": "Phone (family view)", "title": "Login / pairing", "missing": "Not implemented (Milestone 2)"},
    {"group": "Phone (family view)", "title": "Settings", "missing": "Not implemented"},
    {"group": "States", "title": "Empty, loading, error, offline", "missing":
     "No data-driven views exist yet, so there are no such states. "
     "The clock keeps running offline (covered by tests/e2e)."},
]

sim = SimulatedHardware()
router = APIRouter(prefix="/dev", include_in_schema=False)


def _page(request: Request, name: str, **ctx: Any) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {"display_presets": DISPLAY_PRESETS,
                                                      "phone_presets": PHONE_PRESETS, **ctx})


@router.get("", response_class=HTMLResponse)
def landing(request: Request) -> HTMLResponse:
    return _page(request, "landing.html")


@router.get("/simulator", response_class=HTMLResponse)
def simulator(request: Request) -> HTMLResponse:
    return _page(request, "simulator.html")


@router.get("/phone", response_class=HTMLResponse)
def phone(request: Request) -> HTMLResponse:
    return _page(request, "phone.html")


@router.get("/gallery", response_class=HTMLResponse)
def gallery(request: Request) -> HTMLResponse:
    groups: dict[str, list] = {}
    for item in GALLERY:
        groups.setdefault(item["group"], []).append(item)
    return _page(request, "gallery.html", groups=groups)


@router.get("/studio", response_class=HTMLResponse)
def studio(request: Request) -> HTMLResponse:
    return _page(request, "studio.html")


@router.get("/directions", response_class=HTMLResponse)
def directions(request: Request) -> HTMLResponse:
    return _page(request, "directions.html", sets=_screenshot_sets())


@router.get("/proposals/clock", response_class=HTMLResponse)
def proposal_clock(request: Request) -> HTMLResponse:
    from app.main import VERSION
    return templates.TemplateResponse(request, "proposals/clock.html", {"version": VERSION})


@router.get("/api/hardware")
def hardware_status() -> dict:
    return sim.status()


@router.patch("/api/hardware")
def hardware_update(changes: dict = Body(...)) -> dict:
    try:
        return sim.update(changes)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/api/hardware/reset")
def hardware_reset() -> dict:
    sim.reset()
    return sim.status()


@router.post("/api/hardware/wifi/connect")
def hardware_wifi_connect(body: dict = Body(...)) -> dict:
    return sim.wifi_connect(str(body.get("ssid", "")), str(body.get("password", "")))


@router.post("/api/hardware/power/{action}")
def hardware_power(action: str) -> dict:
    try:
        return sim.power_action(action)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


SHOTS_DIR = DEV_DIR.parents[1] / "docs" / "screenshots"
OUTPUT_DIR = DEV_DIR.parents[1] / ".devoutput"


def _screenshot_sets() -> dict:
    """Design-direction screenshots (scripts/reference_shots.py): the full local set in .devoutput/
    if present, else the curated set committed under docs/screenshots/directions/."""
    for root, url in ((OUTPUT_DIR / "directions", "/dev/output/directions"),
                      (SHOTS_DIR / "directions", "/dev/shots/directions")):
        if root.exists() and any(root.iterdir()):
            return {"url": url, "local": root == OUTPUT_DIR / "directions",
                    "dirs": {d.name: sorted(f.name for f in d.iterdir() if f.suffix in (".jpg", ".png"))
                             for d in sorted(root.iterdir()) if d.is_dir()}}
    return {"url": "", "local": False, "dirs": {}}


def mount_dev(app: FastAPI) -> None:
    app.mount("/dev/static", StaticFiles(directory=DEV_DIR / "static"), name="dev-static")
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/dev/shots", StaticFiles(directory=SHOTS_DIR), name="dev-shots")
    OUTPUT_DIR.mkdir(exist_ok=True)
    app.mount("/dev/output", StaticFiles(directory=OUTPUT_DIR), name="dev-output")
    app.include_router(router)
    app.include_router(reference.router)
