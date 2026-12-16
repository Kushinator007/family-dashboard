"""Family dashboard web app.

Audiences (docs/ARCHITECTURE.md):
- Kiosk: Chromium on the Pi itself. Recognised by a localhost client address; no login.
- Family: parents' phones on the home Wi-Fi. Log in once; session cookie + CSRF token.
"""
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import auth, calendar, db, tasks

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.5.1"
LOCAL_HOSTS = {"127.0.0.1", "::1"}
# Caddy (deploy/caddy/Caddyfile) sets this header on every request it forwards from the
# LAN, overwriting any client-supplied value. Requests without it come from the Pi itself.
LAN_HEADER = "x-dashboard-via"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.migrate()
    yield


app = FastAPI(title="Family Dashboard", version=VERSION, docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.globals["REPEATS"] = tasks.REPEATS

STARTED_AT = time.monotonic()
# Last time the kiosk page checked in. The kiosk watchdog (deploy/kiosk/kiosk.sh)
# restarts Chromium when the page stops checking in, e.g. a white screen after power loss.
_last_display_ping: float | None = None


class LoginRequired(Exception):
    pass


@app.exception_handler(LoginRequired)
def _to_login(_request: Request, _exc: LoginRequired) -> RedirectResponse:
    return RedirectResponse("/login", status_code=303)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "frame-ancestors 'none'; form-action 'self'"
    )
    return response


# ---------- helpers ----------

def is_local(request: Request) -> bool:
    """True only for the kiosk browser on the Pi itself (not proxied LAN requests)."""
    return (request.client is not None and request.client.host in LOCAL_HOSTS
            and LAN_HEADER not in request.headers)


def via_https(request: Request) -> bool:
    return request.headers.get(LAN_HEADER) == "lan" or request.url.scheme == "https"


def require_local(request: Request) -> None:
    if not is_local(request):
        raise LoginRequired()
    origin = request.headers.get("origin")
    if origin and not origin.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
        raise LoginRequired()


def current_session(request: Request, conn):
    session = auth.load_session(conn, request.cookies.get(auth.COOKIE_NAME))
    if session is None:
        raise LoginRequired()
    return session


def check_csrf(session, token: str | None) -> None:
    if not auth.csrf_ok(session, token):
        raise LoginRequired()


def family_members(conn):
    return conn.execute("SELECT id, name, color FROM users ORDER BY name").fetchall()


def assignee_or_none(conn, value: str | None) -> int | None:
    if not value:
        return None
    row = conn.execute("SELECT id FROM users WHERE id = ?", (value,)).fetchone()
    return row["id"] if row else None


# ---------- kiosk ----------

@app.get("/", include_in_schema=False)
def root(request: Request) -> RedirectResponse:
    return RedirectResponse("/display" if is_local(request) else "/tasks", status_code=303)


def _display_context(conn) -> dict:
    return {
        "events": calendar.agenda(conn, date.today(), 3)[:5],
        "open": tasks.open_tasks(conn, date.today().isoformat())[:8],
        "done_today": tasks.checked_list(conn, tasks.local_midnight_utc(), date.today().isoformat())[:6],
        "today": date.today().isoformat(),
    }


@app.get("/display", response_class=HTMLResponse)
def display(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = _display_context(conn)
    return templates.TemplateResponse(request, "display.html", {"version": VERSION, **ctx})


@app.get("/display/tasks", response_class=HTMLResponse)
def display_tasks(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = _display_context(conn)
    return templates.TemplateResponse(request, "_display_tasks.html", ctx)


@app.get("/display/events", response_class=HTMLResponse)
def display_events(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = _display_context(conn)
    return templates.TemplateResponse(request, "_display_events.html", ctx)


@app.post("/display/tasks/{task_id}/toggle", response_class=HTMLResponse)
def display_toggle(request: Request, task_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        tasks.toggle(conn, task_id, None)
        tasks.audit(conn, None, "kiosk", "toggle", task_id)
        ctx = _display_context(conn)
    return templates.TemplateResponse(request, "_display_tasks.html", ctx)


@app.post("/api/v1/display/ping", status_code=204)
def display_ping(request: Request) -> Response:
    require_local(request)
    global _last_display_ping
    _last_display_ping = time.monotonic()
    return Response(status_code=204)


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


# ---------- login ----------

@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> HTMLResponse:
    with db.get_conn() as conn:
        members = family_members(conn)
    return templates.TemplateResponse(request, "login.html", {"members": members, "error": None})


@app.post("/login", response_class=HTMLResponse)
def login(request: Request, name: str = Form(...), password: str = Form(...)) -> Response:
    client = request.headers.get("x-forwarded-for", "") or (request.client.host if request.client else "?")
    with db.get_conn() as conn:
        members = family_members(conn)
        if auth.login_blocked(client):
            return templates.TemplateResponse(
                request, "login.html",
                {"members": members, "error": "Too many tries. Wait 15 minutes."}, status_code=429)
        user = conn.execute("SELECT id, password_hash FROM users WHERE name = ?", (name,)).fetchone()
        if user is None or not auth.verify_password(password, user["password_hash"]):
            auth.record_failure(client)
            return templates.TemplateResponse(
                request, "login.html", {"members": members, "error": "Wrong name or password."},
                status_code=401)
        auth.clear_failures(client)
        token = auth.create_session(conn, user["id"])
        tasks.audit(conn, user["id"], "phone", "login")
    response = RedirectResponse("/tasks", status_code=303)
    response.set_cookie(auth.COOKIE_NAME, token, max_age=auth.SESSION_DAYS * 86400,
                        httponly=True, samesite="lax", secure=via_https(request))
    return response


@app.post("/logout")
def logout(request: Request, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        auth.delete_session(conn, request.cookies.get(auth.COOKIE_NAME))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(auth.COOKIE_NAME)
    return response


# ---------- reminders (phones) ----------

@app.get("/tasks", response_class=HTMLResponse)
def tasks_page(request: Request) -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        today = date.today().isoformat()
        checked = tasks.checked_list(conn, tasks.local_midnight_utc(), today)
        shown = {t["id"] for t in checked}
        ctx = {
            "session": session,
            "open": tasks.open_tasks(conn, today),
            "checked": checked,
            "done": [t for t in tasks.completed_since(conn, tasks.local_midnight_utc(days_ago=7))
                     if t["id"] not in shown],
            "members": family_members(conn),
            "today": today,
            "tomorrow": (date.today() + timedelta(days=1)).isoformat(),
        }
    return templates.TemplateResponse(request, "tasks.html", ctx)


@app.post("/tasks")
def add_task(request: Request, title: str = Form(...), due_date: str = Form(""),
             assignee: str = Form(""), notes: str = Form(""), repeat: str = Form(""),
             csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title, notes = tasks.clean(title, notes)
        if title:
            task_id = tasks.create(conn, title, notes, tasks.valid_due(due_date),
                                   assignee_or_none(conn, assignee), session["user_id"],
                                   tasks.valid_repeat(repeat))
            tasks.audit(conn, session["user_id"], "phone", "create", task_id)
    return RedirectResponse("/tasks", status_code=303)


@app.post("/tasks/{task_id}/toggle")
def toggle_task(request: Request, task_id: int, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        tasks.toggle(conn, task_id, session["user_id"])
        tasks.audit(conn, session["user_id"], "phone", "toggle", task_id)
    return RedirectResponse("/tasks", status_code=303)


@app.get("/tasks/{task_id}/edit", response_class=HTMLResponse)
def edit_form(request: Request, task_id: int) -> Response:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        task = tasks.get_task(conn, task_id)
        if task is None:
            return RedirectResponse("/tasks", status_code=303)
        members = family_members(conn)
    return templates.TemplateResponse(request, "edit.html",
                                      {"session": session, "task": task, "members": members})


@app.post("/tasks/{task_id}")
def save_task(request: Request, task_id: int, title: str = Form(...), due_date: str = Form(""),
              assignee: str = Form(""), notes: str = Form(""), repeat: str = Form(""),
              csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title, notes = tasks.clean(title, notes)
        if title:
            tasks.update(conn, task_id, title, notes, tasks.valid_due(due_date),
                         assignee_or_none(conn, assignee), tasks.valid_repeat(repeat))
            tasks.audit(conn, session["user_id"], "phone", "update", task_id)
    return RedirectResponse("/tasks", status_code=303)


@app.post("/tasks/{task_id}/delete")
def delete_task(request: Request, task_id: int, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        tasks.soft_delete(conn, task_id)
        tasks.audit(conn, session["user_id"], "phone", "delete", task_id)
    return RedirectResponse("/tasks", status_code=303)


# ---------- calendar (phones) ----------

@app.get("/calendar", response_class=HTMLResponse)
def calendar_page(request: Request) -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        ctx = {
            "session": session,
            "items": calendar.agenda(conn, date.today(), 14),
            "members": family_members(conn),
            "sync": calendar.sync_status(conn),
            "today": date.today().isoformat(),
        }
    return templates.TemplateResponse(request, "calendar.html", ctx)


@app.post("/calendar")
def add_event(request: Request, title: str = Form(...), day: str = Form(...), start_time: str = Form(""),
              end_time: str = Form(""), owner: str = Form(""), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title = title.strip()[:calendar.MAX_TITLE]
        parsed = calendar.parse_form(day, start_time, end_time)
        if title and parsed:
            event_id = calendar.create(conn, title, *parsed, assignee_or_none(conn, owner), session["user_id"])
            tasks.audit(conn, session["user_id"], "phone", "event-create", event_id)
    return RedirectResponse("/calendar", status_code=303)


@app.get("/calendar/{event_id}/edit", response_class=HTMLResponse)
def edit_event_form(request: Request, event_id: int) -> Response:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        event = calendar.get_event(conn, event_id)
        if event is None:
            return RedirectResponse("/calendar", status_code=303)
        members = family_members(conn)
    ctx = {"session": session, "event": event, "members": members,
           "day": event["starts_at"][:10],
           "start_time": "" if event["all_day"] else event["starts_at"][11:16],
           "end_time": (event["ends_at"] or "")[11:16]}
    return templates.TemplateResponse(request, "event_edit.html", ctx)


@app.post("/calendar/{event_id}")
def save_event(request: Request, event_id: int, title: str = Form(...), day: str = Form(...),
               start_time: str = Form(""), end_time: str = Form(""), owner: str = Form(""),
               csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title = title.strip()[:calendar.MAX_TITLE]
        parsed = calendar.parse_form(day, start_time, end_time)
        if title and parsed:
            calendar.update(conn, event_id, title, *parsed, assignee_or_none(conn, owner))
            tasks.audit(conn, session["user_id"], "phone", "event-update", event_id)
    return RedirectResponse("/calendar", status_code=303)


@app.post("/calendar/{event_id}/delete")
def delete_event(request: Request, event_id: int, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        calendar.soft_delete(conn, event_id)
        tasks.audit(conn, session["user_id"], "phone", "event-delete", event_id)
    return RedirectResponse("/calendar", status_code=303)
