"""Dev-only entry point for the reference instance (started by scripts/reference.py).

Runs the original FamilyFrame app exactly as `python -m familyframe` does, plus one change made
from outside its code: its Content-Security-Policy `frame-ancestors 'self'` also allows this
repo's dev studio origin, so /dev/studio can show it in an iframe. The reference's own source is
not modified. Never used outside development.
"""
import os
import sys

import uvicorn

from familyframe.config import load_config
from familyframe.main import create_app

STUDIO = os.environ.get("FF_STUDIO_ORIGINS", "http://127.0.0.1:* http://localhost:*")


class AllowStudioFraming:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def patched(message):
            if message["type"] == "http.response.start":
                message["headers"] = [
                    (k, v.replace(b"frame-ancestors 'self'", f"frame-ancestors 'self' {STUDIO}".encode()))
                    if k.lower() == b"content-security-policy" else (k, v)
                    for k, v in message.get("headers", [])]
            await send(message)
        await self.app(scope, receive, patched)


def main() -> None:
    cfg = load_config()
    cfg.ensure_dirs()
    os.environ.setdefault("TMPDIR", str(cfg.tmp_dir))
    uvicorn.run(AllowStudioFraming(create_app()), host=cfg.host, port=cfg.port, log_level="info",
                access_log=False, proxy_headers=False, timeout_graceful_shutdown=5)


if __name__ == "__main__":
    sys.exit(main())
