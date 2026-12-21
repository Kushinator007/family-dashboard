"""Family dashboard web app.

Audiences (docs/ARCHITECTURE.md):
- Kiosk: Chromium on the Pi itself. Recognised by a localhost client address; no login.
- Family: parents' phones on the home Wi-Fi. Log in once; session cookie + CSRF token.
"""
import ipaddress
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import clocktools, schedules, widgets, lists, messages, notes, admin, auth, calendar, db, modes, photos, settings, tasks, weather

BASE_DIR = Path(__file__).resolve().parent
VERSION = "0.16.0"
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


def static_url(name: str) -> str:
    """/static/<name>?v=<mtime>: a deploy changes the file's time, so the kiosk's browser can't keep a stale copy."""
    try:
        return f"/static/{name}?v={int((BASE_DIR / 'static' / name).stat().st_mtime)}"
    except OSError:
        return f"/static/{name}"


templates.env.globals["static_url"] = static_url
templates.env.globals["SHOW_OPTIONS"] = tasks.SHOW_OPTIONS


def _hm12(hhmm: str | None) -> str:
    """'08:30' -> '8:30 AM' (US-style for the family)."""
    if not hhmm:
        return ""
    h, m = int(hhmm[:2]), hhmm[3:5]
    return f"{(h % 12) or 12}:{m} {'AM' if h < 12 else 'PM'}"


templates.env.filters["hm12"] = _hm12


def _short_date(iso: str | None) -> str:
    """'2026-12-19' -> 'Sat' within the next 6 days, else 'Dec 19'."""
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    days = (d - date.today()).days
    if days == 1:
        return "tomorrow"
    if 1 < days <= 6:
        return d.strftime("%a")
    return f"{d.strftime('%b')} {d.day}"


templates.env.filters["short_date"] = _short_date

STARTED_AT = time.monotonic()
# Last time the kiosk page checked in. The kiosk watchdog (deploy/kiosk/kiosk.sh)
# restarts Chromium when the page stops checking in, e.g. a white screen after power loss.
_last_display_ping: float | None = None
# Bumped by the admin page; the kiosk watchdog restarts Chromium when it sees the number change.
_screen_restarts = 0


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
    if request.url.path.startswith("/static/"):
        # Always revalidate (cheap 304 via ETag); together with static_url()'s ?v= this stops stale CSS/JS after a deploy.
        response.headers["Cache-Control"] = "no-cache"
    return response


# ---------- helpers ----------

def is_local(request: Request) -> bool:
    """True only for the kiosk browser on the Pi itself (not proxied LAN requests)."""
    return (request.client is not None and request.client.host in LOCAL_HOSTS
            and LAN_HEADER not in request.headers)


_TAILNET_NETS = [ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48")]
# Tailscale never assigns this range (kept free for ChromeOS) and its firewall lets it in on other interfaces,
# so a device on the home Wi-Fi could use it to pose as a Tailscale address. Never trust it (Pi check 2026-12-20).
_NOT_TAILNET = [ipaddress.ip_network("100.115.92.0/23")]


def via_tailnet(request: Request) -> bool:
    """Set by Caddy's admin site, which only answers Tailscale addresses (deploy/caddy/Caddyfile).
    Uvicorn trusts Caddy's X-Forwarded-For, so request.client is the real Tailscale address."""
    if request.headers.get(LAN_HEADER) != "tailnet" or request.client is None:
        return False
    host = request.client.host
    if host in LOCAL_HOSTS:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(ip in net for net in _TAILNET_NETS) and not any(ip in net for net in _NOT_TAILNET)


def via_https(request: Request) -> bool:
    return (request.headers.get(LAN_HEADER) == "lan" or request.url.scheme == "https"
            or via_household_site(request))


SITE_HEADER = "x-dashboard-site"
HOUSEHOLD_NAME = auth.HOUSEHOLD_NAME


def via_household_site(request: Request) -> bool:
    """Caddy's household site (https://famdash.<tailnet>.ts.net, Tailscale addresses only) adds
    X-Dashboard-Site: household; the other sites strip it. Decision A1 (2026-12-17)."""
    return request.headers.get(SITE_HEADER) == "household" and via_tailnet(request)


household_user_id = auth.household_user_id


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
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
    hidden = " WHERE disabled = 0" if "disabled" in cols else ""
    return conn.execute(f"SELECT id, name, color FROM users{hidden} ORDER BY name").fetchall()


def assignee_or_none(conn, value: str | None) -> int | None:
    if not value:
        return None
    row = conn.execute("SELECT id FROM users WHERE id = ?", (value,)).fetchone()
    return row["id"] if row else None


# ---------- installable phone app (PWA) ----------

MANIFEST = {
    "name": "Family", "short_name": "Family", "id": "/screen", "start_url": "/screen", "scope": "/",
    "display": "standalone", "background_color": "#111111", "theme_color": "#111111",
    "icons": [{"src": "/static/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
              {"src": "/static/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
              {"src": "/static/icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
}


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest() -> JSONResponse:
    return JSONResponse(MANIFEST, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js", include_in_schema=False)
def service_worker() -> Response:
    """At the site root so it covers every phone page. Its version follows the static files, so a deploy refreshes
    the phone's cached CSS/JS."""
    static = BASE_DIR / "static"
    stamp = max(int(f.stat().st_mtime) for f in static.rglob("*") if f.is_file())
    body = (static / "sw.js").read_text(encoding="utf-8").replace("__VERSION__", f"{VERSION}-{stamp}")
    return Response(body, media_type="text/javascript", headers={"Cache-Control": "no-cache"})


# ---------- kiosk ----------

@app.get("/", include_in_schema=False)
def root(request: Request) -> RedirectResponse:
    return RedirectResponse("/display" if is_local(request) else "/screen", status_code=303)


def _display_context(conn) -> dict:
    open_all = tasks.open_tasks(conn, date.today().isoformat())
    return {
        "events": calendar.agenda(conn, date.today(), 3)[:5],
        "weather": weather.current(conn),
        "units": settings.get_all(conn)["units"],
        "open": open_all[:6],
        "open_more": max(0, len(open_all) - 6),
        "done_today": tasks.checked_list(conn, tasks.local_midnight_utc(), date.today().isoformat())[:6],
        "today": date.today().isoformat(),
    }


@app.get("/display", response_class=HTMLResponse)
def display(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        mode = modes.current(conn)
        if mode == "dashboard":
            ctx = {**widgets.context(conn), "tap": widgets.TAP}   # Home = the six family cards (Anton, 2026-12-17)
        elif mode == "calendar":
            ctx = {**calendar.month_view(conn, date.today()), "upcoming": calendar.agenda(conn, date.today(), 14)[:9],
                   "today_date": date.today()}
        elif mode == "notes":
            ctx = {"notes": notes.active(conn)[:notes.MAX_NOTES], "note_colors": notes.COLORS,
                   "lists": lists.all_lists(conn, display_only=True)[:2]}
        elif mode == "clock":
            ctx = {"cities": clocktools.CITIES, "timer_minutes": clocktools.TIMER_MINUTES}
        elif mode == "reminders":
            ctx = _reminders_context(conn)
        elif mode == "messages":
            ctx = {"msgs": _recent_messages(conn)}
        else:
            ctx = {}
        dock = settings.get_all(conn)["dock"]
    if mode == "dashboard":
        name = "modes/family.html"
    elif not modes.MODES[mode]["ready"]:
        name = "modes/placeholder.html"
    else:
        name = f"modes/{mode}.html"
    return templates.TemplateResponse(request, name, {"version": VERSION, "mode": mode,
                                                      "mode_info": modes.MODES[mode],
                                                      **dock_context(dock, mode), **ctx})


def dock_context(dock_setting: str, mode: str) -> dict:
    """What the dock partial (_dock.html) needs: the buttons and whether it shows on this screen."""
    return {"mode": mode, "dock_on": modes.dock_visible(dock_setting, mode),
            "dock_items": [(k, modes.DOCK_LABELS.get(k, modes.MODES[k]["label"])) for k in modes.DOCK]}


def _reminders_context(conn) -> dict:
    today = date.today().isoformat()
    open_all = tasks.open_tasks(conn, today)
    return {"open": open_all[:7], "open_more": max(0, len(open_all) - 7),
            "done_today": tasks.checked_list(conn, tasks.local_midnight_utc(), today)[:2],
            "later": tasks.upcoming(conn, today)[:6], "today": today}


def _recent_messages(conn) -> list:
    active_ids = {m["id"] for m in messages.active(conn)}
    rows = conn.execute("SELECT m.*, u.color AS color FROM messages m LEFT JOIN users u ON u.id = m.created_by "
                        "ORDER BY m.created_at DESC, m.id DESC LIMIT 6").fetchall()
    return [dict(r, live=r["id"] in active_ids) for r in rows]


@app.get("/display/reminders", response_class=HTMLResponse)
def display_reminders(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = _reminders_context(conn)
    return templates.TemplateResponse(request, "modes/_reminders_list.html", ctx)


@app.get("/display/messages", response_class=HTMLResponse)
def display_messages(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = {"msgs": _recent_messages(conn)}
    return templates.TemplateResponse(request, "modes/_messages_list.html", ctx)


@app.get("/display/clock/state.json")
def display_clock_state(request: Request) -> JSONResponse:
    require_local(request)
    with db.get_conn() as conn:
        return JSONResponse(clocktools.state(conn))


@app.post("/display/clock")
def display_clock_action(request: Request, action: str = Form(""), minutes: str = Form("")) -> JSONResponse:
    """Timer and stopwatch buttons on the screen (kiosk only)."""
    require_local(request)
    if action not in clocktools.ACTIONS:
        return JSONResponse({"error": "unknown action"}, status_code=400)
    with db.get_conn() as conn:
        st = clocktools.act(conn, action, minutes)
        tasks.audit(conn, None, "kiosk", "clock-" + action, minutes)
    return JSONResponse(st)


@app.post("/display/mode")
def display_switch_mode(request: Request, mode: str = Form("")) -> Response:
    """A tap on the screen's dock. Kiosk only (require_local), like the other kiosk taps; htmx reloads the page."""
    require_local(request)
    with db.get_conn() as conn:
        chosen = modes.set_mode(conn, mode)
        tasks.audit(conn, None, "kiosk", "screen-mode", chosen)
    return Response(status_code=204, headers={"HX-Refresh": "true"})


@app.get("/display/mode.json")
def display_mode(request: Request) -> JSONResponse:
    require_local(request)
    with db.get_conn() as conn:
        return JSONResponse({"mode": modes.current(conn)})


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


@app.get("/display/tasks/{task_id}", response_class=HTMLResponse)
def display_task_detail(request: Request, task_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        task = tasks.get_task(conn, task_id)
    if task is None:
        return HTMLResponse("")
    return templates.TemplateResponse(request, "_display_detail.html", {"t": task})


@app.get("/display/blank", response_class=HTMLResponse)
def display_blank(request: Request) -> HTMLResponse:
    require_local(request)
    return HTMLResponse("")


@app.post("/display/tasks/{task_id}/done", response_class=HTMLResponse)
def display_detail_done(request: Request, task_id: int) -> HTMLResponse:
    """Tick off from the detail card (never un-ticks), then close the card."""
    require_local(request)
    with db.get_conn() as conn:
        row = conn.execute("SELECT completed_at FROM tasks WHERE id = ? AND deleted_at IS NULL", (task_id,)).fetchone()
        if row is not None and row["completed_at"] is None:
            tasks.toggle(conn, task_id, None)
            tasks.audit(conn, None, "kiosk", "toggle", task_id)
    return HTMLResponse("", headers={"HX-Trigger": "tasks-changed"})


@app.post("/display/tasks/{task_id}/toggle", response_class=HTMLResponse)
def display_toggle(request: Request, task_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        tasks.toggle(conn, task_id, None)
        tasks.audit(conn, None, "kiosk", "toggle", task_id)
        ctx = _display_context(conn)
    # Reminders mode swaps nothing and reloads its own list on this event (no inline script: CSP).
    return templates.TemplateResponse(request, "_display_tasks.html", ctx, headers={"HX-Trigger": "tasks-changed"})


@app.post("/api/v1/display/ping", status_code=204)
def display_ping(request: Request) -> Response:
    require_local(request)
    global _last_display_ping
    _last_display_ping = time.monotonic()
    return Response(status_code=204)


@app.get("/display/photos.json")
def display_photos(request: Request, album: str = "background") -> JSONResponse:
    require_local(request)
    with db.get_conn() as conn:
        items = [{"url": f"/media/photos/{p['filename']}", "fit": p["fit"]} for p in photos.for_screen(conn, album)]
        if album == "theater" and settings.get_all(conn)["theater_style"] == "static":
            items = items[:1]
    return JSONResponse({"photos": items})


@app.get("/display/alerts", response_class=HTMLResponse)
def display_alerts(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        items = tasks.alerts(conn)
    return templates.TemplateResponse(request, "_display_alerts.html", {"alerts": items[:3]})


@app.post("/display/alerts/{task_id}/done", response_class=HTMLResponse)
def display_alert_done(request: Request, task_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        row = conn.execute("SELECT completed_at FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is not None and row["completed_at"] is None:   # never un-tick from the pop-up
            tasks.toggle(conn, task_id, None)
            tasks.audit(conn, None, "kiosk", "alert-done", task_id)
        items = tasks.alerts(conn)
    return templates.TemplateResponse(request, "_display_alerts.html", {"alerts": items[:3]},
                                      headers={"HX-Trigger": "tasks-changed"})


@app.post("/display/alerts/{task_id}/snooze", response_class=HTMLResponse)
def display_alert_snooze(request: Request, task_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        tasks.snooze(conn, task_id, 10)
        tasks.audit(conn, None, "kiosk", "alert-snooze", task_id)
        items = tasks.alerts(conn)
    return templates.TemplateResponse(request, "_display_alerts.html", {"alerts": items[:3]})


@app.get("/display/config.json")
def display_config(request: Request) -> JSONResponse:
    """Night-mode hours for the kiosk; it checks every few minutes so changes apply without a reload."""
    require_local(request)
    with db.get_conn() as conn:
        s = settings.get_all(conn)
    return JSONResponse({"night_enabled": s["night_enabled"] == "1",
                         "night_start": s["night_start"], "night_end": s["night_end"],
                         "night_dim": int(s["night_dim"]), "photo_minutes": float(s["photo_minutes"])})


@app.get("/display/weather", response_class=HTMLResponse)
def display_weather(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = {"weather": weather.current(conn), "units": settings.get_all(conn)["units"]}
    return templates.TemplateResponse(request, "_display_weather.html", ctx)


# ---------- settings (phones) ----------

@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, saved: int = 0, error: str = "") -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        s = settings.get_all(conn)
        wx = weather.current(conn)
        wx_err = conn.execute("SELECT error FROM weather_cache WHERE id = 1").fetchone()
        current_mode = modes.current(conn)
        family_layout = widgets.layout(conn)
        sched = schedules.all_schedules(conn)
    return templates.TemplateResponse(request, "settings.html", {
        "modes": modes.MODES, "current_mode": current_mode, "family_layout": family_layout,
        "WIDGETS": widgets.WIDGETS, "SLOT_NAMES": widgets.SLOT_NAMES, "schedules": sched, "DAYS": schedules.DAYS,
        "PHOTO_MINUTES": settings.PHOTO_MINUTES, "NIGHT_DIM": settings.NIGHT_DIM,
        "DOCK_SETTINGS": modes.DOCK_SETTINGS,
        "session": session, "s": s, "weather": wx, "weather_error": wx_err["error"] if wx_err else None,
        "saved": saved, "error": error[:200]})


@app.post("/screen-mode")
def phone_set_mode(request: Request, mode: str = Form(""), back: str = Form(""),
                   csrf_token: str = Form("")) -> RedirectResponse:
    """Any household phone may switch the screen (Anton, 2026-12-17). Start = that mode, Stop = the dashboard."""
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        chosen = modes.set_mode(conn, mode)
        tasks.audit(conn, session["user_id"], "phone", "screen-mode", chosen)
    if back == "/screen" or (back.startswith("/screen/") and back[8:] in modes.MODES):
        return RedirectResponse(back + "?saved=1", status_code=303)
    return RedirectResponse("/settings?saved=1", status_code=303)


# ---------- screen pages (phones): a Home page for the dashboard, one page per mode (docs/DESIGN.md) ----------

SCREEN_OPTIONS = {"dock": modes.DOCK_SETTINGS, "photo_minutes": settings.PHOTO_MINUTES, "theme": settings.THEMES}


def _theme_class() -> str:
    """Body class for the background colour preset (docs/DESIGN.md); one cheap settings read per page."""
    try:
        with db.get_conn() as conn:
            key = settings.get_all(conn)["theme"]
    except Exception:  # noqa: BLE001  (a page must still render if the database is unavailable)
        key = "black"
    return "theme-" + (key if key in settings.THEMES else "black")


templates.env.globals["theme_class"] = _theme_class
templates.env.globals["THEMES"] = settings.THEMES


def _screen_context(conn, session) -> dict:
    s = settings.get_all(conn)
    current = modes.current(conn)
    try:
        left = int(float(s["mode_set_at"]) + modes.RETURN_AFTER - time.time())
    except ValueError:
        left = 0
    return {"session": session, "s": s, "modes": modes.MODES, "current_mode": current,
            "dock_items": dock_context(s["dock"], current)["dock_items"],
            "minutes_left": max(0, left // 60 + 1) if current != modes.DEFAULT and left > 0 else 0,
            "return_at": _hm12(time.strftime("%H:%M", time.localtime(time.time() + left)))
                         if current != modes.DEFAULT and left > 0 else "",
            "DOCK_SETTINGS": modes.DOCK_SETTINGS, "PHOTO_MINUTES": settings.PHOTO_MINUTES,
            "clock": clocktools.state(conn), "timer_minutes": clocktools.TIMER_MINUTES,
            "note_colors": notes.COLORS, "note_count": len(notes.active(conn)),
            "list_kinds": lists.KINDS, "list_colors": lists.COLORS, "list_count": len(lists.all_lists(conn)),
            "theater_count": len(photos.album_ids(conn, "theater")), "photo_count": len(photos.all_photos(conn)),
            "all_photos": photos.all_photos(conn), "theater_ids": photos.album_ids(conn, "theater"),
            "album_max": photos.ALBUM_MAX,
            "THEATER_INTERVALS": settings.THEATER_INTERVALS}


@app.get("/screen", response_class=HTMLResponse)
def screen_home(request: Request, saved: int = 0) -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        ctx = _screen_context(conn, session)
    return templates.TemplateResponse(request, "screen.html", {**ctx, "saved": saved})


@app.get("/screen/{mode}")
def screen_mode_page(request: Request, mode: str, saved: int = 0, added: int = 0, failed: str = "",
                     album: str = "") -> Response:
    if mode not in modes.MODES or mode == modes.DEFAULT:
        return RedirectResponse("/screen", status_code=303)
    with db.get_conn() as conn:
        session = current_session(request, conn)
        ctx = _screen_context(conn, session)
    return templates.TemplateResponse(request, "screen_mode.html", {**ctx, "mode": mode, "m": modes.MODES[mode],
                                                                    "saved": saved, "added": added,
                                                                    "failed": failed[:300], "album_full": album == "full"})


@app.post("/screen/clock/control")
def phone_clock_control(request: Request, action: str = Form(""), minutes: str = Form(""),
                        csrf_token: str = Form("")) -> RedirectResponse:
    """Timer and stopwatch from the phone's Clock page."""
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        if action in clocktools.ACTIONS:
            clocktools.act(conn, action, minutes)
            tasks.audit(conn, session["user_id"], "phone", "clock-" + action, minutes)
    return RedirectResponse("/screen/clock?saved=1", status_code=303)


@app.post("/screen/photo")
def phone_theater(request: Request, action: str = Form(""), photo_id: int = Form(0), style: str = Form(""),
                  csrf_token: str = Form("")) -> RedirectResponse:
    """Theater page: static photo or slideshow photos (docs/DESIGN.md)."""
    msg = ""
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        known = photo_id and conn.execute("SELECT 1 FROM photos WHERE id = ?", (photo_id,)).fetchone()
        if action == "style" and style in ("static", "slideshow"):
            settings.put(conn, theater_style=style)
        elif action == "static" and known:
            ids = photos.album_ids(conn, "theater")
            settings.put(conn, theater_style="static",
                         album_theater=",".join(map(str, [photo_id] + [i for i in ids if i != photo_id][:photos.ALBUM_MAX - 1])))
        elif action == "slide" and known:
            msg = photos.toggle_album(conn, "theater", photo_id)
        else:
            return RedirectResponse("/screen/photo", status_code=303)
        tasks.audit(conn, session["user_id"], "phone", "theater-" + action, photo_id or style)
    return RedirectResponse("/screen/photo?saved=1" + ("&album=full" if msg == "full" else ""), status_code=303)


@app.post("/screen/options")
async def save_screen_options(request: Request) -> RedirectResponse:
    """Per-mode options on the screen pages. Only whitelisted settings; others are left as they are."""
    form = await request.form()
    back = str(form.get("back", "/screen"))
    if back in ("/settings", "/settings#dock", "/settings#look"):
        anchor = back.partition("#")[2] or "dock"
        back = "/settings#" + anchor
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, str(form.get("csrf_token", "")))
        values = {k: str(form[k]) for k, allowed in SCREEN_OPTIONS.items() if k in form and str(form[k]) in allowed}
        if values:
            settings.put(conn, **values)
            tasks.audit(conn, session["user_id"], "phone", "screen-options", ",".join(sorted(values)))
    if back.startswith("/settings#"):
        return RedirectResponse("/settings?saved=1#" + back.partition("#")[2], status_code=303)
    if not (back == "/screen" or (back.startswith("/screen/") and back[8:] in modes.MODES)):
        back = "/screen"
    return RedirectResponse(back + "?saved=1", status_code=303)


@app.post("/family-layout")
def save_family_layout(request: Request, slot0: str = Form(""), slot1: str = Form(""), slot2: str = Form(""),
                       slot3: str = Form(""), slot4: str = Form(""), slot5: str = Form(""), slot6: str = Form(""),
                       csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        widgets.set_layout(conn, [slot0, slot1, slot2, slot3, slot4, slot5, slot6])
        tasks.audit(conn, session["user_id"], "phone", "family-layout")
    return RedirectResponse("/settings?saved=1#family", status_code=303)


@app.post("/schedules")
async def add_schedule(request: Request) -> RedirectResponse:
    form = await request.form()
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, str(form.get("csrf_token", "")))
        days = [int(d) for d in form.getlist("days") if str(d).isdigit()]
        sid = schedules.create(conn, str(form.get("name", "")), days, str(form.get("start", "")),
                               str(form.get("end", "")), str(form.get("mode", "")))
        if sid:
            tasks.audit(conn, session["user_id"], "phone", "schedule-add", sid)
    err = "" if sid else "&error=Pick+at+least+one+day+and+different+start+and+end+times."
    return RedirectResponse(f"/settings?saved={1 if sid else 0}{err}#schedules", status_code=303)


@app.post("/schedules/{sid}")
def edit_schedule(request: Request, sid: int, action: str = Form("toggle"), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        (schedules.delete if action == "delete" else schedules.toggle)(conn, sid)
        tasks.audit(conn, session["user_id"], "phone", f"schedule-{action}", sid)
    return RedirectResponse("/settings#schedules", status_code=303)


@app.post("/settings")
def save_settings(request: Request, night_enabled: str = Form(""), night_start: str = Form(""),
                  night_end: str = Form(""), place: str = Form(""), units: str = Form("F"),
                  photo_minutes: str = Form("5"), night_dim: str = Form("82"), section: str = Form("all"),
                  csrf_token: str = Form("")) -> RedirectResponse:
    """section: "night" (Settings & admin), "weather" (the Weather tile's page) or "all" (older form)."""
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        old = settings.get_all(conn)
    error = ""
    values: dict[str, str] = {}
    if section in ("night", "all"):
        values.update(night_enabled="1" if night_enabled else "0",
                      night_dim=night_dim if night_dim in settings.NIGHT_DIM else "82")
        start, end = settings.valid_hhmm(night_start), settings.valid_hhmm(night_end)
        if start and end:
            values.update(night_start=start, night_end=end)
        else:
            error = "Night hours must look like 22:00."
    if section == "all":
        values["photo_minutes"] = photo_minutes if photo_minutes in settings.PHOTO_MINUTES else "5"
    if section in ("weather", "all"):
        values["units"] = "C" if units == "C" else "F"
        place = place.strip()
        if not place:
            values.update(weather_place="", weather_lat="", weather_lon="")
        elif place != old["weather_place"]:
            try:
                found = weather.geocode(place)   # network call outside the DB transaction
            except Exception:
                found, error = None, "Couldn't look up that town right now; try again in a minute."
            if found:
                values.update(weather_place=found["place"], weather_lat=found["lat"], weather_lon=found["lon"])
            elif not error:
                error = f"Couldn't find a town called “{place[:60]}”. Try adding the state, e.g. “Springfield, Illinois”."
    with db.get_conn() as conn:
        settings.put(conn, **values)
        tasks.audit(conn, session["user_id"], "phone", "settings-" + section)
        changed = (values.get("weather_lat", old["weather_lat"]) != old["weather_lat"]
                   or values.get("units", old["units"]) != old["units"])
        if changed:
            weather.clear(conn)
    if changed:
        with db.get_conn() as conn:
            weather.refresh(conn)
    from urllib.parse import urlencode
    page = "/weather" if section == "weather" else "/settings"
    return RedirectResponse(page + "?" + urlencode({"saved": 0 if error else 1, "error": error}), status_code=303)


@app.get("/weather", response_class=HTMLResponse)
def weather_page(request: Request, saved: int = 0, error: str = "") -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        s = settings.get_all(conn)
        wx = weather.current(conn)
        wx_err = conn.execute("SELECT error FROM weather_cache WHERE id = 1").fetchone()
    return templates.TemplateResponse(request, "weather.html", {
        "session": session, "s": s, "weather": wx, "weather_error": wx_err["error"] if wx_err else None,
        "saved": saved, "error": error[:200]})


# ---------- photos (phones upload; kiosk and logged-in phones view) ----------

def _media(request: Request, folder, name: str) -> Response:
    if not is_local(request):
        with db.get_conn() as conn:
            current_session(request, conn)
    path = photos.safe_path(folder, name)
    if path is None:
        return Response(status_code=404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.get("/media/photos/{name}")
def media_photo(request: Request, name: str) -> Response:
    return _media(request, photos.photo_dir(), name)


@app.get("/media/thumbs/{name}")
def media_thumb(request: Request, name: str) -> Response:
    return _media(request, photos.thumb_dir(), name)


@app.get("/photos", response_class=HTMLResponse)
def photos_page(request: Request, added: int = 0, failed: str = "") -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        items = photos.all_photos(conn)
        albums = {a: photos.album_ids(conn, a) for a in photos.ALBUMS}
    return templates.TemplateResponse(request, "photos.html", {
        "session": session, "photos": items, "added": added, "failed": failed[:300],
        "max_photos": photos.MAX_PHOTOS, "albums": albums, "album_names": photos.ALBUMS,
        "album_max": photos.ALBUM_MAX, "album_msg": request.query_params.get("album", "")})


@app.post("/photos")
async def upload_photos(request: Request, files: list[UploadFile] = File(default=[]),
                        album: str = Form(""), csrf_token: str = Form("")) -> RedirectResponse:
    """album="theater" (from the Theater page): new photos join the slideshow and the page returns there."""
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
    added, failed = 0, []
    for f in files[:30]:
        raw = await f.read(photos.MAX_UPLOAD_BYTES + 1)
        await f.close()
        if not raw:
            continue
        try:
            with db.get_conn() as conn:
                pid = photos.save(conn, raw, session["user_id"])
                tasks.audit(conn, session["user_id"], "phone", "photo-upload", pid)
                if album == "theater":
                    photos.toggle_album(conn, "theater", pid)   # stays out if the slideshow is full
                    settings.put(conn, theater_style="slideshow")
            added += 1
        except photos.PhotoError as exc:
            failed.append(f"{(f.filename or 'photo')[:40]}: {exc}")
    from urllib.parse import urlencode
    page = "/screen/photo" if album == "theater" else "/photos"
    return RedirectResponse(page + "?" + urlencode({"added": added, "failed": "; ".join(failed)}), status_code=303)


@app.post("/photos/{photo_id}/fit")
def photo_fit(request: Request, photo_id: int, fit: str = Form("fit"), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        photos.set_fit(conn, photo_id, fit)
    return RedirectResponse("/photos", status_code=303)


@app.get("/display/notes", response_class=HTMLResponse)
def display_notes(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = {"notes": notes.active(conn)[:notes.MAX_NOTES], "note_colors": notes.COLORS}
    return templates.TemplateResponse(request, "modes/_notes_board.html", ctx)


@app.get("/display/message", response_class=HTMLResponse)
def display_message(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        items = messages.active(conn)
    return templates.TemplateResponse(request, "_display_message.html", {"msg": items[0] if items else None})


@app.post("/display/message/{message_id}/dismiss", response_class=HTMLResponse)
def display_message_dismiss(request: Request, message_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        messages.dismiss(conn, message_id)
        tasks.audit(conn, None, "kiosk", "message-dismiss", message_id)
        items = messages.active(conn)
    return templates.TemplateResponse(request, "_display_message.html", {"msg": items[0] if items else None})


@app.get("/display/lists", response_class=HTMLResponse)
def display_lists(request: Request) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        ctx = {"lists": lists.all_lists(conn, display_only=True)[:2]}
    return templates.TemplateResponse(request, "modes/_lists_column.html", ctx)


@app.post("/display/list-items/{item_id}/toggle", response_class=HTMLResponse)
def display_list_toggle(request: Request, item_id: int) -> HTMLResponse:
    require_local(request)
    with db.get_conn() as conn:
        lists.toggle_item(conn, item_id)
        ctx = {"lists": lists.all_lists(conn, display_only=True)[:2]}
    return templates.TemplateResponse(request, "modes/_lists_column.html", ctx)


@app.get("/messages", response_class=HTMLResponse)
def messages_page(request: Request) -> HTMLResponse:
    return lists_page(request, page="messages")


@app.get("/lists", response_class=HTMLResponse)
def lists_page(request: Request, page: str = "lists") -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        items = lists.all_lists(conn)
        sent = messages.recent(conn, 5)
        live = {m["id"] for m in messages.active(conn)}
    return templates.TemplateResponse(request, "lists.html", {
        "session": session, "lists": items, "kinds": lists.KINDS, "colors": lists.COLORS,
        "max_lists": lists.MAX_LISTS, "messages": sent, "live": live,
        "styles": messages.STYLES, "durations": messages.DURATIONS, "page": page if page == "messages" else "lists"})


@app.post("/lists")
def lists_add(request: Request, name: str = Form(""), kind: str = Form("todo"), color: str = Form("sage"),
              csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        lid = lists.create_list(conn, name, kind, color)
        if lid:
            tasks.audit(conn, session["user_id"], "phone", "list-add", lid)
    return RedirectResponse("/lists", status_code=303)


@app.post("/lists/{list_id}")
def lists_edit(request: Request, list_id: int, action: str = Form(""), text: str = Form(""), name: str = Form(""),
               color: str = Form("sage"), on_display: str = Form(""), hide_done: str = Form(""),
               csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        if action == "add-item":
            lists.add_item(conn, list_id, text)
        elif action == "clear-done":
            lists.clear_done(conn, list_id)
        elif action == "delete":
            lists.delete_list(conn, list_id)
        elif action == "save":
            lists.update_list(conn, list_id, name, color, bool(on_display), bool(hide_done))
        tasks.audit(conn, session["user_id"], "phone", f"list-{action}", list_id)
    return RedirectResponse(f"/lists#list-{list_id}", status_code=303)


@app.post("/list-items/{item_id}")
def list_item_edit(request: Request, item_id: int, action: str = Form("toggle"),
                   csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        row = conn.execute("SELECT list_id FROM list_items WHERE id = ?", (item_id,)).fetchone()
        if action == "delete":
            lists.delete_item(conn, item_id)
        else:
            lists.toggle_item(conn, item_id)
    return RedirectResponse(f"/lists#list-{row['list_id'] if row else ''}", status_code=303)


@app.post("/messages")
def messages_send(request: Request, text: str = Form(""), style: str = Form("banner"), hours: str = Form("24"),
                  csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        mid = messages.create(conn, text, style, hours, session["user_id"], session["name"])
        if mid:
            tasks.audit(conn, session["user_id"], "phone", "message-send", mid)
    return RedirectResponse("/messages", status_code=303)


@app.post("/messages/{message_id}/remove")
def messages_remove(request: Request, message_id: int, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        messages.dismiss(conn, message_id)
    return RedirectResponse("/messages", status_code=303)


@app.get("/notes", response_class=HTMLResponse)
def notes_page(request: Request, edit: int = 0) -> HTMLResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        items = notes.active(conn)
        editing = notes.get(conn, edit) if edit else None
    return templates.TemplateResponse(request, "notes.html", {
        "session": session, "notes": items, "colors": notes.COLORS, "editing": editing,
        "max_notes": notes.MAX_NOTES, "max_len": notes.MAX_LEN})


@app.post("/notes")
def notes_add(request: Request, body: str = Form(""), color: str = Form("yellow"),
              csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        nid = notes.create(conn, body, color, session["user_id"])
        if nid:
            tasks.audit(conn, session["user_id"], "phone", "note-add", nid)
    return RedirectResponse("/notes", status_code=303)


@app.post("/notes/{note_id}")
def notes_edit(request: Request, note_id: int, action: str = Form("save"), body: str = Form(""),
               color: str = Form("yellow"), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        if action == "delete":
            notes.delete(conn, note_id)
        elif action == "pin":
            notes.toggle_pin(conn, note_id)
        elif action == "top":
            notes.to_top(conn, note_id)
        else:
            notes.update(conn, note_id, body, color)
        tasks.audit(conn, session["user_id"], "phone", f"note-{action}", note_id)
    return RedirectResponse("/notes", status_code=303)


@app.post("/photos/{photo_id}/album")
def photo_album(request: Request, photo_id: int, album: str = Form(""), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        result = photos.toggle_album(conn, album, photo_id)
    return RedirectResponse(f"/photos?album={result if result == 'full' else ''}", status_code=303)


@app.post("/photos/{photo_id}/delete")
def delete_photo(request: Request, photo_id: int, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        photos.delete(conn, photo_id)
        tasks.audit(conn, session["user_id"], "phone", "photo-delete", photo_id)
    return RedirectResponse("/photos", status_code=303)


# ---------- admin (Anton, over Tailscale only) ----------

def require_admin(request: Request, conn):
    if not via_tailnet(request):
        raise LoginRequired()
    session = current_session(request, conn)
    if session["role"] != "admin":
        raise LoginRequired()
    return session


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, done: str = "") -> HTMLResponse:
    with db.get_conn() as conn:
        session = require_admin(request, conn)
        audit_rows = conn.execute(
            "SELECT a.at, a.source, a.action, a.target, u.name FROM audit_log a "
            "LEFT JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT 40").fetchall()
        users = conn.execute("SELECT name, role FROM users ORDER BY name").fetchall()
        counts = {
            "open reminders": conn.execute("SELECT COUNT(*) FROM tasks WHERE deleted_at IS NULL "
                                           "AND completed_at IS NULL").fetchone()[0],
            "upcoming events": conn.execute("SELECT COUNT(*) FROM events WHERE deleted_at IS NULL "
                                            "AND starts_at >= date('now')").fetchone()[0],
            "photos": conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0],
        }
        sync = calendar.sync_status(conn)
        wx = weather.current(conn)
        wx_err = conn.execute("SELECT error FROM weather_cache WHERE id = 1").fetchone()
        current_mode = modes.current(conn)
        hh = household_user_id(conn)
        household = {"password_set": auth.household_hash(conn) is not None,
                     "phones": conn.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ? AND expires_at > ?",
                                            (hh, auth._utc(datetime.now(timezone.utc)))).fetchone()[0]}
    now = time.monotonic()
    ctx = {"session": session, "s": admin.summary(), "version": VERSION,
           "app_uptime": round(now - STARTED_AT),
           "ping_age": None if _last_display_ping is None else round(now - _last_display_ping),
           "audit": audit_rows, "users": users, "counts": counts, "sync": sync, "weather": wx,
           "weather_error": wx_err["error"] if wx_err else None, "done": done[:40],
           "modes": modes.MODES, "current_mode": current_mode, "household": household}
    return templates.TemplateResponse(request, "admin.html", ctx)


@app.get("/admin/logs/{name}", response_class=HTMLResponse)
def admin_logs(request: Request, name: str) -> HTMLResponse:
    with db.get_conn() as conn:
        session = require_admin(request, conn)
    if name not in admin.LOGS:
        return HTMLResponse("Unknown log", status_code=404)
    return templates.TemplateResponse(request, "admin_log.html",
                                      {"session": session, "name": name, "text": admin.log(name),
                                       "names": list(admin.LOGS)})


@app.post("/admin/mode")
def admin_set_mode(request: Request, mode: str = Form(""), csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = require_admin(request, conn)
        check_csrf(session, csrf_token)
        chosen = modes.set_mode(conn, mode)
        tasks.audit(conn, session["user_id"], "admin", "screen-mode", chosen)
    return RedirectResponse("/admin?done=mode", status_code=303)


@app.post("/admin/household/sign-out-all")
def admin_household_sign_out_all(request: Request, csrf_token: str = Form("")) -> RedirectResponse:
    """A3: revoke every household phone session (lost phone, changed password). They sign in again once."""
    with db.get_conn() as conn:
        session = require_admin(request, conn)
        check_csrf(session, csrf_token)
        n = auth.revoke_user_sessions(conn, household_user_id(conn))
        tasks.audit(conn, session["user_id"], "admin", "household-sign-out-all", str(n))
    return RedirectResponse("/admin?done=household", status_code=303)


@app.post("/admin/restart-screen")
def admin_restart_screen(request: Request, csrf_token: str = Form("")) -> RedirectResponse:
    global _screen_restarts
    with db.get_conn() as conn:
        session = require_admin(request, conn)
        check_csrf(session, csrf_token)
        tasks.audit(conn, session["user_id"], "admin", "restart-screen")
    _screen_restarts += 1
    return RedirectResponse("/admin?done=screen", status_code=303)


@app.post("/admin/restart-app")
def admin_restart_app(request: Request, csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = require_admin(request, conn)
        check_csrf(session, csrf_token)
        tasks.audit(conn, session["user_id"], "admin", "restart-app")
    import os
    import threading
    # Exit shortly after answering; systemd (Restart=always) starts it again within ~3 s.
    threading.Timer(1.0, lambda: os._exit(0)).start()
    return RedirectResponse("/admin?done=app", status_code=303)


@app.get("/healthz")
def healthz() -> dict:
    now = time.monotonic()
    since = None if _last_display_ping is None else round(now - _last_display_ping)
    return {
        "status": "ok",
        "version": VERSION,
        "uptime_seconds": round(now - STARTED_AT),
        "seconds_since_display_ping": since,
        "screen_restarts": _screen_restarts,
    }


# ---------- login ----------

@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> Response:
    if via_household_site(request):
        # A1: a phone on the household site with no session is signed in as the shared Household person.
        with db.get_conn() as conn:
            if auth.load_session(conn, request.cookies.get(auth.COOKIE_NAME)) is None:
                token = auth.create_session(conn, household_user_id(conn))
                tasks.audit(conn, None, "tailnet", "household-login", request.client.host if request.client else "?")
                response = RedirectResponse("/screen", status_code=303)
                response.set_cookie(auth.COOKIE_NAME, token, max_age=auth.SESSION_DAYS * 86400,
                                    httponly=True, samesite="lax", secure=True)
                return response
    with db.get_conn() as conn:
        ctx = login_context(request, conn)
    return templates.TemplateResponse(request, "login.html", {**ctx, "error": None})


def login_context(request: Request, conn) -> dict:
    """Which sign-in the page offers (A3). Admin site over Tailscale: names (admins). Home Wi-Fi with a household
    password set: that one password. Otherwise the original per-person form."""
    household = auth.household_hash(conn) is not None and not via_tailnet(request)
    return {"members": [] if household else family_members(conn), "household": household}


@app.post("/login", response_class=HTMLResponse)
def login(request: Request, name: str = Form(""), password: str = Form(...)) -> Response:
    # The real client address: uvicorn takes it from Caddy's X-Forwarded-For, which Caddy sets itself
    # (a client-supplied one is replaced; checked on the Pi). Never key the throttle on a raw header.
    client = request.client.host if request.client else "?"
    with db.get_conn() as conn:
        ctx = login_context(request, conn)
        if not name and ctx["household"]:
            # A3: the shared household password unlocks the shared Household person (same as Tailscale phones).
            if auth.household_login_blocked(client):
                return templates.TemplateResponse(
                    request, "login.html", {**ctx, "error": "Too many tries. Wait 15 minutes."}, status_code=429)
            if not auth.verify_password(password, auth.household_hash(conn) or "!"):
                auth.record_household_failure(client)
                return templates.TemplateResponse(
                    request, "login.html", {**ctx, "error": "That isn't the household password."}, status_code=401)
            auth.clear_failures(client)
            uid = household_user_id(conn)
            token = auth.create_session(conn, uid)
            tasks.audit(conn, None, "lan", "household-login", client)
            response = RedirectResponse("/screen", status_code=303)
            response.set_cookie(auth.COOKIE_NAME, token, max_age=auth.SESSION_DAYS * 86400,
                                httponly=True, samesite="lax", secure=via_https(request))
            return response
        if auth.login_blocked(client):
            return templates.TemplateResponse(
                request, "login.html", {**ctx, "error": "Too many tries. Wait 15 minutes."}, status_code=429)
        # Disabled people (including Household) can never sign in by name.
        user = conn.execute("SELECT id, password_hash FROM users WHERE name = ? AND disabled = 0", (name,)).fetchone()
        if user is None or not auth.verify_password(password, user["password_hash"]):
            auth.record_failure(client)
            return templates.TemplateResponse(
                request, "login.html", {**ctx, "error": "Wrong name or password."}, status_code=401)
        auth.clear_failures(client)
        token = auth.create_session(conn, user["id"])
        tasks.audit(conn, user["id"], "phone", "login")
    response = RedirectResponse("/admin" if via_tailnet(request) else "/screen", status_code=303)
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
            "upcoming": tasks.upcoming(conn, today),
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
             due_time: str = Form(""), show: str = Form(""), important: str = Form(""),
             csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title, notes = tasks.clean(title, notes)
        if title:
            task_id = tasks.create(conn, title, notes, tasks.valid_due(due_date),
                                   assignee_or_none(conn, assignee), session["user_id"],
                                   tasks.valid_repeat(repeat), tasks.valid_time(due_time),
                                   tasks.parse_show(show, tasks.valid_repeat(repeat)), bool(important))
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
              due_time: str = Form(""), show: str = Form(""), important: str = Form(""),
              csrf_token: str = Form("")) -> RedirectResponse:
    with db.get_conn() as conn:
        session = current_session(request, conn)
        check_csrf(session, csrf_token)
        title, notes = tasks.clean(title, notes)
        if title:
            tasks.update(conn, task_id, title, notes, tasks.valid_due(due_date),
                         assignee_or_none(conn, assignee), tasks.valid_repeat(repeat),
                         tasks.valid_time(due_time), tasks.parse_show(show, tasks.valid_repeat(repeat)),
                         bool(important))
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
