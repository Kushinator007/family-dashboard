"""Family dashboard web app.

Milestone 1: a placeholder kiosk page (clock, date, background) and a health
endpoint. The server binds to 127.0.0.1 only; see docs/SECURITY.md.

Development tools (simulator, previews, simulated hardware) live in app/dev
and are mounted only when FAMILY_DASHBOARD_DEV=1. The systemd unit never sets
it, so the Pi serves exactly the routes below. See docs/DEVELOPMENT.md.
"""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.1.0"
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def dev_mode_enabled() -> bool:
    return os.environ.get("FAMILY_DASHBOARD_DEV") == "1"


def create_app(dev: bool | None = None) -> FastAPI:
    app = FastAPI(title="Family Dashboard", version=VERSION, docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse("/display")

    @app.get("/display", response_class=HTMLResponse)
    def display(request: Request) -> HTMLResponse:
        """Full-screen kiosk view shown on the Pi's touchscreen."""
        return templates.TemplateResponse(request, "display.html", {"version": VERSION})

    @app.get("/healthz")
    def healthz() -> dict:
        return {"status": "ok", "version": VERSION}

    if dev_mode_enabled() if dev is None else dev:
        from app.dev import mount_dev  # imported only in development

        mount_dev(app)
    return app


app = create_app()
