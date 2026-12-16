"""Development server: the production app with the dev tools around it.

    uvicorn app.dev.server:app --host 127.0.0.1 --port 8000     (scripts/dev.py does this)

The production app (app.main.app) is mounted unchanged; nothing in app/main.py knows about
development. The systemd unit on the Pi runs app.main:app, so none of this can load there.

What this wrapper adds, development only:
- /dev/* pages and APIs (simulator, studio, gallery, demo data, reference bridge);
- a demo database in .devdata/ (never the Pi's), seeded on first start;
- framing allowed from this origin, so the studio can show the real pages in iframes
  (production sends X-Frame-Options: DENY and frame-ancestors 'none'; those are rewritten
  here, on the way out, and nowhere else);
- requests to /admin are marked as coming over Tailscale, so the admin page can be reviewed
  without a tailnet (the admin login is still required).
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV_DB = ROOT / ".devdata" / "dashboard.db"
# Before importing the app: point it at the dev database, never /var/lib/family-dashboard.
os.environ.setdefault("DASHBOARD_DB", str(DEV_DB))
Path(os.environ["DASHBOARD_DB"]).parent.mkdir(parents=True, exist_ok=True)

from fastapi import FastAPI  # noqa: E402

from app import db  # noqa: E402
from app.dev import demo, mount_dev  # noqa: E402
from app.main import app as production  # noqa: E402


class DevOnlyHeaders:
    """ASGI middleware: allow same-origin framing and emulate the Tailscale admin route."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["path"] == "/admin" or scope["path"].startswith("/admin/"):
            headers = [(k, v) for k, v in scope["headers"] if k != b"x-dashboard-via"]
            scope = dict(scope, headers=headers + [(b"x-dashboard-via", b"tailnet")])

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                out = []
                for k, v in message.get("headers", []):
                    if k.lower() == b"x-frame-options":
                        v = b"SAMEORIGIN"
                    elif k.lower() == b"content-security-policy":
                        v = v.replace(b"frame-ancestors 'none'", b"frame-ancestors 'self'")
                    out.append((k, v))
                message = dict(message, headers=out)
            await send(message)

        await self.app(scope, receive, send_wrapper)


def create_dev_app(seed: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Mounted apps don't get lifespan events, so run production's startup work here.
        db.migrate()
        if seed and demo.is_empty():
            demo.seed()
        yield

    app = FastAPI(title="Family Dashboard (development)", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)
    app.add_middleware(DevOnlyHeaders)
    mount_dev(app)
    app.mount("/", production)
    return app


app = create_dev_app()
