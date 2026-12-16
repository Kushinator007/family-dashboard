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

from fastapi import APIRouter, HTTPException

ROOT = Path(__file__).resolve().parents[2]
CREDS = ROOT / ".reference" / "demo-admin.json"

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
MOCK_ACTIONS = {"wifi-down", "wifi-up", "time-unsynced", "time-synced", "reminder", "message", "hotspot-watchdog"}

router = APIRouter(prefix="/dev/api/reference", include_in_schema=False)


class Reference:
    def __init__(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf: str | None = None

    @staticmethod
    def creds() -> dict | None:
        try:
            return json.loads(CREDS.read_text())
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


ref = Reference()


@router.get("")
def status() -> dict:
    c = ref.creds()
    if not c:
        return {"running": False}
    try:
        scenes = ref.call("GET", "/api/scenes")
        program = ref.call("GET", "/api/program")
        settings = ref.call("GET", "/api/settings")
    except HTTPException as e:
        return {"running": False, "error": e.detail}
    return {"running": True, "base": ref.base(), "username": c["username"], "password": c["password"],
            "scenes": [{"id": s["id"], "type": s["type"], "name": s["name"]} for s in scenes],
            "program": program, "directions": {k: v["label"] for k, v in DIRECTIONS.items()},
            "appearance": {k: settings.get(k) for k in ("theme", "font", "accent", "photo_fit")}}


@router.post("/show/{scene_id}")
def show(scene_id: int) -> dict:
    return ref.call("POST", "/api/program/show", {"scene_id": scene_id})


@router.post("/back")
def back_to_usual() -> dict:
    return ref.call("DELETE", "/api/program/override")


@router.post("/direction/{key}")
def direction(key: str) -> dict:
    d = DIRECTIONS.get(key)
    if not d:
        raise HTTPException(404, "unknown direction")
    ref.call("PATCH", "/api/settings", d["settings"])
    return {"ok": True, "direction": d["label"]}


@router.post("/messages/clear")
def clear_messages() -> dict:
    """Dismiss every message on the frame (so one screenshot's message doesn't leak into the next)."""
    msgs = ref.call("GET", "/api/messages") or []
    for m in msgs:
        ref.call("POST", f"/api/messages/{m['id']}/dismiss")
    return {"dismissed": len(msgs)}


@router.post("/mock/{action}")
def mock(action: str) -> dict:
    if action not in MOCK_ACTIONS:
        raise HTTPException(404, "unknown action")
    return ref.call("POST", f"/dev/mock/{action}", auth=False)
