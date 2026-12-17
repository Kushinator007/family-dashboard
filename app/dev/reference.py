"""Dev-only bridge to the reference instance of the original FamilyFrame (scripts/reference.py).

The studio page runs on this app's origin and can't call the reference's API directly (different
port, CSRF), so these endpoints do it server-side with the local demo admin. Loopback only,
development only. Nothing here is part of the product.
"""
from __future__ import annotations

import http.cookiejar
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import RedirectResponse

ROOT = Path(__file__).resolve().parents[2]
CREDS = ROOT / ".reference" / "demo-admin.json"
CREDS_FIXES = ROOT / ".reference" / "demo-admin-fixes.json"   # the copy with proposed visual fixes (port 8101)

# Design directions expressed purely as the reference's own appearance settings.
DIRECTIONS: dict[str, dict[str, Any]] = {
    "a": {"label": "A · Warm household", "settings": {"theme": "cream", "font": "serif", "accent": "terracotta",
                                                       "photo_fit": "fill"}},
    "b": {"label": "B · Modern minimalist (light)", "settings": {"theme": "light", "font": "sans", "accent": "ocean",
                                                                  "photo_fit": "fill"}},
    "b-dark": {"label": "B · Modern minimalist (dark)", "settings": {"theme": "dark", "font": "sans", "accent": "ocean",
                                                                      "photo_fit": "fill"}},
    "c": {"label": "C · Photography-first", "settings": {"theme": "dark", "font": "serif", "accent": "sand",
                                                          "photo_fit": "crop", "photo_clock_overlay": True,
                                                          "show_captions": True}},
}
MOCK_ACTIONS = {"wifi-down", "wifi-up", "time-unsynced", "time-synced", "reminder", "message", "hotspot-watchdog",
                "internet-down", "internet-up", "tailscale-down", "tailscale-up"}  # last four: scripts/reference_serve.py

# Appearance settings the studio can change, with the values the original accepts (services/settings.py).
APPEARANCE: dict[str, list] = {
    "theme": ["cream", "light", "dark", "auto"],
    "accent": ["terracotta", "sage", "ocean", "plum", "sand"],
    "font": ["serif", "sans"],
    "photo_fit": ["fill", "fit", "crop"],
    "ui_scale": [0.8, 0.9, 1.0, 1.1, 1.25],
    "clock_24h": [False, True],
    "photo_clock_overlay": [True, False],
    "show_captions": [True, False],
}
DEFAULT_APPEARANCE = {"theme": "cream", "accent": "terracotta", "font": "serif", "photo_fit": "fill", "ui_scale": 1.0,
                      "clock_24h": False, "photo_clock_overlay": True, "show_captions": True}

# Extra scenes created in the reference's demo data so every layout and widget can be reviewed
# (the built-in set leaves out the noticeboard layout and several widgets). Names start with
# REVIEW so they're easy to tell apart and to remove.
REVIEW = "Review · "
REVIEW_SCENES: list[tuple[str, str, dict]] = [
    ("Layout: Photo with clock", "dashboard", {"layout": "photo-clock"}),
    ("Layout: Photo & household", "dashboard", {"layout": "split"}),
    ("Layout: Calendar focus", "dashboard", {"layout": "calendar-focus"}),
    ("Layout: Clock & events", "dashboard", {"layout": "clock-agenda"}),
    ("Layout: Family noticeboard", "dashboard", {"layout": "noticeboard"}),
    ("Layout: Everything", "dashboard", {"layout": "multi"}),
    ("Widgets 1: clock, photo, agenda, list, notes, month", "dashboard", {"layout": "multi", "widgets": {
        "a": {"type": "clock", "config": {"style": "compact"}}, "b": {"type": "photo"},
        "c": {"type": "agenda", "config": {"days": 5}}, "d": {"type": "checklist"}, "e": {"type": "notes"},
        "f": {"type": "month"}}}),
    ("Widgets 2: date, message, text, countdown, dates", "dashboard", {"layout": "multi", "widgets": {
        "a": {"type": "date"}, "b": {"type": "message"}, "c": {"type": "text", "config": {"text": "Welcome home"}},
        "d": {"type": "countdown"}, "e": {"type": "birthdays"}, "f": {"type": "clock", "config": {"style": "analog"}}}}),
    ("Clock: date", "clock", {"style": "date"}),
    ("Clock: over photo", "clock", {"style": "photo"}),
    ("Calendar: agenda", "calendar", {"view": "agenda"}),
]
PHONE_PAGES = [
    ("", "Home"), ("photos", "Photos"), ("photos/album/all", "Photos: all"), ("photos/album/favorites", "Photos: favourites"),
    ("calendar", "Calendar"), ("calendar/new", "Calendar: new event"), ("lists", "Lists"), ("frame", "Frame"),
    ("frame/appearance", "Frame: appearance"), ("frame/slideshow", "Frame: slideshow"),
    ("frame/schedule", "Frame: schedules"), ("frame/scene/new", "Frame: new screen"), ("settings", "Settings"),
    ("settings/people", "Settings: people"), ("settings/wifi", "Settings: Wi-Fi"),
    ("settings/storage", "Settings: storage"), ("settings/backup", "Settings: backup"),
    ("settings/system", "Settings: system"),
]

router = APIRouter(prefix="/dev/api/reference", include_in_schema=False)


class Reference:
    def __init__(self, target: str = "ref") -> None:
        self.target = target
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf: str | None = None

    def creds(self) -> dict | None:
        try:
            return json.loads((CREDS if self.target == "ref" else CREDS_FIXES).read_text())
        except (OSError, ValueError):
            return None

    def base(self) -> str:
        c = self.creds()
        if not c:
            raise HTTPException(503, "Reference not running. Start it: python scripts/dev.py --reference")
        return f"http://127.0.0.1:{c['port']}"

    def call(self, method: str, path: str, body: Any = None, auth: bool = True) -> Any:
        base = self.base()
        if auth and not self.csrf:
            self.login()
        req = urllib.request.Request(base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "X-CSRF-Token": self.csrf or ""})
        try:
            with self.opener.open(req, timeout=5) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and auth and self.csrf:
                self.csrf = None  # session expired or reference restarted: sign in again once
                return self.call(method, path, body, auth)
            raise HTTPException(e.code, e.read().decode()[:300]) from e
        except (urllib.error.URLError, OSError) as e:
            raise HTTPException(503, f"Reference not reachable at {base}: {e}") from e

    def login(self) -> None:
        c = self.creds() or {}
        out = self.call("POST", "/api/auth/login", {"username": c.get("username"), "password": c.get("password")},
                        auth=False)
        self.csrf = out["csrf"]


REFS = {"ref": Reference("ref"), "fixes": Reference("fixes")}
ref = REFS["ref"]


def pick(target: str) -> Reference:
    if target not in REFS:
        raise HTTPException(404, "unknown target")
    return REFS[target]


def ensure_review_scenes(target: str = "ref") -> int:
    """Create the REVIEW scenes that are missing. Returns how many were created."""
    r = pick(target)
    scenes = r.call("GET", "/api/scenes")
    have = {s["name"] for s in scenes}
    wanted = {REVIEW + name for name, _, _ in REVIEW_SCENES}
    made = 0
    for name, kind, config in REVIEW_SCENES:
        if REVIEW + name not in have:
            r.call("POST", "/api/scenes", {"name": REVIEW + name, "type": kind, "config": config})
            made += 1
    seen: set[str] = set()
    for s in scenes:   # tidy up duplicates and review scenes this version no longer defines
        if s["name"].startswith(REVIEW) and (s["name"] in seen or s["name"] not in wanted):
            r.call("DELETE", f"/api/scenes/{s['id']}")
        seen.add(s["name"])
    return made


def _group(s: dict) -> str:
    if s["name"].startswith(REVIEW):
        return "Review: layouts" if "Layout:" in s["name"] else "Review: widgets and styles"
    return "Built-in screens" if s.get("builtin") else "Screens added on the phone"


@router.get("")
def status(target: str = "ref") -> dict:
    r = pick(target)
    c = r.creds()
    if not c:
        return {"running": False}
    try:
        ensure_review_scenes(target)
        scenes = r.call("GET", "/api/scenes")
        program = r.call("GET", "/api/program")
        settings = r.call("GET", "/api/settings")
    except HTTPException as e:
        return {"running": False, "error": e.detail}
    prog = program.get("program", program) if isinstance(program, dict) else {}
    return {"running": True, "base": r.base(), "username": c["username"], "password": c["password"],
            "scenes": [{"id": s["id"], "type": s["type"], "name": s["name"], "group": _group(s)} for s in scenes],
            "program": program, "now": {"source": prog.get("source"), "label": prog.get("label"),
                                        "night": prog.get("night")},
            "directions": {k: v["label"] for k, v in DIRECTIONS.items()},
            "appearance": {k: settings.get(k) for k in APPEARANCE}, "appearance_options": APPEARANCE,
            "phone_pages": [{"hash": h, "label": label} for h, label in PHONE_PAGES]}


@router.post("/appearance")
def appearance(body: dict = Body(...), target: str = "ref") -> dict:
    """Change one or more appearance settings (only the keys and values listed in APPEARANCE)."""
    r = pick(target)
    patch = {k: v for k, v in body.items() if k in APPEARANCE and v in APPEARANCE[k]}
    if not patch or len(patch) != len(body):
        raise HTTPException(422, "unknown appearance setting or value")
    r.call("PATCH", "/api/settings", patch)
    return {"ok": True, **patch}


@router.post("/restore-defaults")
def restore_defaults(target: str = "ref") -> dict:
    """Back to the representative demo state: usual schedule, direction A, no messages, review scenes present."""
    r = pick(target)
    r.call("DELETE", "/api/program/override")
    r.call("PATCH", "/api/settings", DEFAULT_APPEARANCE)
    cleared = clear_messages(target)["dismissed"]
    made = ensure_review_scenes(target)
    return {"ok": True, "messages_dismissed": cleared, "review_scenes_created": made}


@router.post("/message/{style}")
def send_message(style: str, target: str = "ref") -> dict:
    """A sample family message on the frame: banner or full screen."""
    r = pick(target)
    if style not in ("banner", "fullscreen"):
        raise HTTPException(404, "unknown style")
    text = "Dinner's at 7 tonight. See you there!" if style == "banner" else "Happy birthday, Robin! 🎂"
    return r.call("POST", "/api/messages", {"text": text, "style": style, "minutes": 60})


@router.post("/show/{scene_id}")
def show(scene_id: int, target: str = "ref") -> dict:
    r = pick(target)
    return r.call("POST", "/api/program/show", {"scene_id": scene_id})


@router.post("/back")
def back_to_usual(target: str = "ref") -> dict:
    r = pick(target)
    return r.call("DELETE", "/api/program/override")


@router.post("/direction/{key}")
def direction(key: str, target: str = "ref") -> dict:
    r = pick(target)
    d = DIRECTIONS.get(key)
    if not d:
        raise HTTPException(404, "unknown direction")
    r.call("PATCH", "/api/settings", d["settings"])
    return {"ok": True, "direction": d["label"]}


@router.post("/messages/clear")
def clear_messages(target: str = "ref") -> dict:
    """Dismiss every message on the frame (so one screenshot's message doesn't leak into the next)."""
    r = pick(target)
    msgs = r.call("GET", "/api/messages") or []
    for m in msgs:
        r.call("POST", f"/api/messages/{m['id']}/dismiss")
    return {"dismissed": len(msgs)}


@router.post("/mock/{action}")
def mock(action: str, target: str = "ref") -> dict:
    r = pick(target)
    if action not in MOCK_ACTIONS:
        raise HTTPException(404, "unknown action")
    return r.call("POST", f"/dev/mock/{action}", auth=False)


@router.get("/phone-login")
def phone_login(page: str = "", target: str = "ref") -> RedirectResponse:
    """Open the original's phone app signed in as the demo admin.

    Signs in server-side with a fresh session and hands the browser that session's cookie.
    Cookies are per host, not per port, so the instance's wrapper (scripts/reference_serve.py)
    names its cookies `ff_session__<port>`: the original (8100), the fixes copy (8101) and
    production (`fd_session`, 8000) never read or overwrite each other's. Local demo data only."""
    r = pick(target)
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    c = r.creds() or {}
    req = urllib.request.Request(r.base() + "/api/auth/login", method="POST",
                                 data=json.dumps({"username": c.get("username"), "password": c.get("password")}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        opener.open(req, timeout=5).read()
    except (urllib.error.URLError, OSError) as e:
        raise HTTPException(503, f"Reference not reachable: {e}") from e
    cookie = next((ck for ck in jar if ck.name.startswith("ff_session__")), None)
    if not cookie:
        raise HTTPException(502, "Reference sign-in returned no session")
    page = page if all(ch.isalnum() or ch in "/-_" for ch in page) else ""
    response = RedirectResponse(f"{r.base()}/app/#/{page}", status_code=303)
    response.set_cookie(cookie.name, cookie.value, httponly=True, samesite="lax", path="/")
    return response
