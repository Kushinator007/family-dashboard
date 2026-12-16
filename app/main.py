"""Family dashboard web app.

Milestone 1: a placeholder kiosk page (clock, date, background) and a health
endpoint. The server binds to 127.0.0.1 only; see docs/SECURITY.md.
"""
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.1.1"

app = FastAPI(title="Family Dashboard", version=VERSION, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

STARTED_AT = time.monotonic()
# Last time the kiosk page checked in. The kiosk watchdog (deploy/kiosk/kiosk.sh)
# restarts Chromium when the page stops checking in, e.g. a white screen after power loss.
_last_display_ping: float | None = None


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/display")


@app.get("/display", response_class=HTMLResponse)
def display(request: Request) -> HTMLResponse:
    """Full-screen kiosk view shown on the Pi's touchscreen."""
    return templates.TemplateResponse(request, "display.html", {"version": VERSION})


@app.post("/api/v1/display/ping", status_code=204)
def display_ping() -> None:
    global _last_display_ping
    _last_display_ping = time.monotonic()


@app.get("/healthz")
def healthz() -> dict:
    now = time.monotonic()
    since = None if _last_display_ping is None else round(now - _last_display_ping)
    return {
        "status": "ok",
        "version": VERSION,
        "uptime_seconds": round(now - STARTED_AT),
        "seconds_since_display_ping": since,
    }
