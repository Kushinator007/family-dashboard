"""Family dashboard web app.

Milestone 1: a placeholder kiosk page (clock, date, background) and a health
endpoint. The server binds to 127.0.0.1 only; see docs/SECURITY.md.
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.1.0"

app = FastAPI(title="Family Dashboard", version=VERSION, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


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
