"""Dev-only entry point for the reference instance (started by scripts/reference.py).

Runs the original FamilyFrame app exactly as `python -m familyframe` does, plus two changes made
from outside its code (its source is not modified; never used outside development):

1. Its Content-Security-Policy `frame-ancestors 'self'` also allows this repo's dev studio origin,
   so /dev/studio can show it in an iframe.
2. Cookie isolation. Browsers scope cookies by host, not port, so the dev server (8000), the
   original (8100) and the fixes copy (8101) on 127.0.0.1 would otherwise share cookies: the
   original's `ff_session` from 8100 would overwrite 8101's, and production's `fd_session` would be
   sent to both. Here every cookie the app sets gets the suffix `__<port>`; on the way in only
   cookies with this instance's suffix are passed on (suffix removed), all others are dropped.
"""
import os
import sys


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


class IsolateCookies:
    """Give this instance's cookies their own names (see the module docstring)."""

    def __init__(self, app, port: int):
        self.app = app
        self.suffix = f"__{port}"

    def _incoming(self, header: bytes) -> bytes:
        keep = []
        for part in header.decode("latin-1").split(";"):
            name, sep, value = part.strip().partition("=")
            if sep and name.endswith(self.suffix):
                keep.append(f"{name[: -len(self.suffix)]}={value}")
        return "; ".join(keep).encode("latin-1")

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = [(k, self._incoming(v)) if k == b"cookie" else (k, v) for k, v in scope["headers"]]
        scope = dict(scope, headers=[(k, v) for k, v in headers if not (k == b"cookie" and not v)])

        async def patched(message):
            if message["type"] == "http.response.start":
                out = []
                for k, v in message.get("headers", []):
                    if k.lower() == b"set-cookie":
                        name, sep, rest = v.partition(b"=")
                        v = name + self.suffix.encode() + sep + rest
                    out.append((k, v))
                message["headers"] = out
            await send(message)
        await self.app(scope, receive, patched)


def wrap(app, port: int):
    return IsolateCookies(AllowStudioFraming(app), port)


def main() -> None:
    import uvicorn
    from familyframe.config import load_config
    from familyframe.main import create_app

    cfg = load_config()
    cfg.ensure_dirs()
    os.environ.setdefault("TMPDIR", str(cfg.tmp_dir))
    uvicorn.run(wrap(create_app(), cfg.port), host=cfg.host, port=cfg.port, log_level="info",
                access_log=False, proxy_headers=False, timeout_graceful_shutdown=5)


if __name__ == "__main__":
    sys.exit(main())
