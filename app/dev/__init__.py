"""Development-only routes: landing page, studio, touchscreen simulator, phone preview,
interface gallery, demo data controls and the simulated-hardware API.

Mounted by app.dev.server (the dev wrapper around the production app), never by app.main,
so the Pi can't serve any of it. Every page here wraps the *real* app routes in iframes;
nothing here is a second copy of the interface.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.dev import demo, reference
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

# Everything the gallery can show: real routes of the production app (demo data, signed in as a
# demo user where needed). Entries without a url are listed so the gap is visible, not faked.
K = "Display (kiosk)"
P = "Phone (family view)"
GALLERY = [
    {"group": K, "title": "Dashboard: clock, weather, events, reminders, photo", "url": "/display", "w": 1024, "h": 600},
    {"group": K, "title": "Dashboard, 800 × 480", "url": "/display", "w": 800, "h": 480},
    {"group": K, "title": "Dashboard, 1280 × 720", "url": "/display", "w": 1280, "h": 720},
    {"group": K, "title": "Dashboard, portrait 600 × 1024", "url": "/display", "w": 600, "h": 1024},
    {"group": K, "title": "Night mode, timed-reminder pop-up, empty and busy states",
     "missing": "Forced from the Studio (Production → Show), so they don't depend on the time of day."},
    {"group": P, "title": "Sign in", "url": "/login", "w": 390, "h": 844, "login": False},
    {"group": P, "title": "Reminders", "url": "/tasks", "w": 390, "h": 844},
    {"group": P, "title": "Calendar", "url": "/calendar", "w": 390, "h": 844},
    {"group": P, "title": "Photos", "url": "/photos", "w": 390, "h": 844},
    {"group": P, "title": "Settings", "url": "/settings", "w": 390, "h": 844},
    {"group": "Admin (Tailscale only on the Pi)", "title": "Status page", "url": "/admin", "w": 1024, "h": 768,
     "as": "Admin"},
]
for _g in GALLERY:
    if "url" in _g and _g.get("login", True) and not _g["url"].startswith("/display"):
        _g["src"] = f"/dev/login/{_g.get('as', 'Alex')}?next={_g['url']}"
    elif "url" in _g:
        _g["src"] = _g["url"]

# Phone pages of the production app, for the studio's page picker.
PRODUCTION_PHONE_PAGES = [("/login", "Sign in"), ("/tasks", "Reminders"), ("/calendar", "Calendar"),
                          ("/photos", "Photos"), ("/settings", "Settings"), ("/admin", "Admin status (as Admin)")]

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


@router.get("/proposals/display", response_class=HTMLResponse)
def proposal_display(request: Request) -> HTMLResponse:
    """The production kiosk page (template, data, scripts unchanged) plus one proposed stylesheet."""
    from app import db
    from app import settings
    from app.main import VERSION, _display_context, dock_context
    from app.main import templates as production_templates
    with db.get_conn() as conn:
        ctx = {**_display_context(conn), **dock_context(settings.get_all(conn)["dock"], "dashboard")}
    html = production_templates.get_template("display.html").render({"request": request, "version": VERSION, **ctx})
    html = html.replace("</head>", '  <!-- PROPOSAL (dev only): responsive sizes, see the stylesheet header -->\n'
                        '  <link rel="stylesheet" href="/dev/static/proposals/display-responsive.css">\n</head>', 1)
    return HTMLResponse(html)


@router.get("/proposals/clock", include_in_schema=False)
def proposal_clock_moved() -> RedirectResponse:
    return RedirectResponse("/dev/proposals/display", status_code=301)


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


# ---------- production demo data and review states ----------

@router.get("/api/production")
def production_status() -> dict:
    return {"states": demo.STATES, "people": [p[0] for p in demo.PEOPLE], "password": demo.DEMO_PASSWORD,
            "phone_pages": [{"url": u, "label": label} for u, label in PRODUCTION_PHONE_PAGES]}


@router.post("/api/production/reset")
def production_reset() -> dict:
    return demo.seed()


@router.post("/api/production/state/{name}")
def production_state(name: str) -> dict:
    try:
        return demo.apply_state(name)
    except KeyError as exc:
        raise HTTPException(404, "unknown state") from exc


@router.get("/login/{name}")
def dev_login(name: str, next: str = "/tasks") -> RedirectResponse:
    """Sign the browser in as a demo user (dev database only), then open `next`."""
    from app import auth
    if not next.startswith("/") or next.startswith("//"):
        next = "/tasks"
    try:
        token = demo.login_token(name)
    except KeyError as exc:
        raise HTTPException(404, "no such demo user; reset the demo data") from exc
    response = RedirectResponse(next, status_code=303)
    response.set_cookie(auth.COOKIE_NAME, token, httponly=True, samesite="lax")
    return response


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


@router.post("/api/screenshot")
def screenshot(request: Request, body: dict = Body(...)) -> dict:
    """Capture what a studio pane shows, at its real size, into .devoutput/screenshots/ (dev only).

    Renders the pane's URL in a fresh headless browser (Playwright, requirements-e2e.txt). Only
    this dev server and the loopback reference instances can be captured."""
    import re
    import time
    from urllib.parse import urljoin, urlsplit
    url = urljoin(str(request.base_url), str(body.get("url", "")))
    if urlsplit(url).hostname not in ("127.0.0.1", "localhost"):
        raise HTTPException(400, "only local pages can be captured")
    w, h = int(body.get("width", 1024)), int(body.get("height", 600))
    if not (200 <= w <= 3840 and 200 <= h <= 3840):
        raise HTTPException(400, "size out of range")
    label = re.sub(r"[^a-z0-9-]+", "-", str(body.get("label", "screen")).lower()).strip("-")[:60] or "screen"
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise HTTPException(501, "Install requirements-e2e.txt for screenshots") from exc
    out = OUTPUT_DIR / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    name = f"{time.strftime('%Y%m%d-%H%M%S')}-{label}-{w}x{h}.png"
    with sync_playwright() as p:
        browser = None
        for channel in (None, "chrome", "msedge"):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:  # noqa: BLE001 - try the next installed browser
                continue
        if browser is None:
            raise HTTPException(501, "No Chromium, Chrome or Edge found for screenshots")
        page = browser.new_page(viewport={"width": w, "height": h}, locale="en-US",
                                device_scale_factor=1 if w > 600 else 2)
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(1500)                       # fonts, photo fade-in, first refresh
        page.screenshot(path=str(out / name))
        browser.close()
    return {"file": str(out / name), "url": f"/dev/output/screenshots/{name}"}


def mount_dev(app: FastAPI) -> None:
    app.mount("/dev/static", StaticFiles(directory=DEV_DIR / "static"), name="dev-static")
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/dev/shots", StaticFiles(directory=SHOTS_DIR), name="dev-shots")
    OUTPUT_DIR.mkdir(exist_ok=True)
    app.mount("/dev/output", StaticFiles(directory=OUTPUT_DIR), name="dev-output")
    app.include_router(router)
    app.include_router(reference.router)
