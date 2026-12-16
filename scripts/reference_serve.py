"""Dev-only entry point for the reference instance (started by scripts/reference.py).

Runs the original FamilyFrame app exactly as `python -m familyframe` does, plus three changes made
from outside its code (its source is not modified; never used outside development):

1. Its Content-Security-Policy `frame-ancestors 'self'` also allows this repo's dev studio origin,
   so /dev/studio can show it in an iframe.
2. Cookie isolation. Browsers scope cookies by host, not port, so the dev server (8000), the
   original (8100) and the fixes copy (8101) on 127.0.0.1 would otherwise share cookies: the
   original's `ff_session` from 8100 would overwrite 8101's, and production's `fd_session` would be
   sent to both. Here every cookie the app sets gets the suffix `__<port>`; on the way in only
   cookies with this instance's suffix are passed on (suffix removed), all others are dropped.
3. Extra simulated network events for the studio (internet out/back, Tailscale off/on), applied to
   the original's in-memory mock hardware only (`NetworkSim`), and a preview of one proposed backend
   change: /api/status also reports Tailscale to the touchscreen.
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


NET_SIM = ("internet-down", "internet-up", "tailscale-down", "tailscale-up")


class NetworkSim:
    """Extra simulated network events for the studio, next to the original's own /dev/mock/* ones.

    Only for its in-memory mock hardware (refused otherwise) and only from this machine. Changes
    the mock's state, nothing else: the workstation's network is never touched.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] == "http" and scope["method"] == "POST" and path.startswith("/dev/mock/") \
                and path[len("/dev/mock/"):] in NET_SIM:
            await self.simulate(path[len("/dev/mock/"):], scope, send)
            return
        if scope["type"] == "http" and scope["method"] == "GET" and path == "/api/status":
            await self.status_with_tailscale(scope, receive, send)
            return
        await self.app(scope, receive, send)

    async def status_with_tailscale(self, scope, receive, send):
        """PREVIEW of a proposed backend change (proposal A1): /api/status also tells the touchscreen
        whether Tailscale is up and its address. The original only shows this to admins."""
        import json
        start, chunks = {}, []

        async def capture(message):
            if message["type"] == "http.response.start":
                start.update(message)
            else:
                chunks.append(message.get("body", b""))
        await self.app(scope, receive, capture)
        body = b"".join(chunks)
        st = getattr(getattr(self.app, "state", None), "ff", None)
        if start.get("status") == 200 and st is not None and st.hw.caps.tailscale:
            try:
                data = json.loads(body)
                ts = st.hw.tailscale_status()
                data["tailscale"] = {k: ts.get(k) for k in ("installed", "running", "url")}
                body = json.dumps(data).encode()
            except Exception:  # noqa: BLE001 - a preview must never break the page
                pass
        headers = [(k, v) for k, v in start.get("headers", []) if k.lower() != b"content-length"]
        headers.append((b"content-length", str(len(body)).encode()))
        await send({"type": "http.response.start", "status": start.get("status", 500), "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def simulate(self, action, scope, send):
        from starlette.responses import JSONResponse
        st = getattr(getattr(self.app, "state", None), "ff", None)
        client = (scope.get("client") or ("",))[0]
        if st is None or getattr(st.hw, "kind", "") != "mock" or client not in ("127.0.0.1", "::1"):
            response = JSONResponse({"detail": "simulation only"}, status_code=403)
        else:
            hw = st.hw
            if action.startswith("internet-"):
                with hw._lock:
                    if hw.status.mode in ("client", "ethernet"):
                        hw.status.internet = action == "internet-up"
            elif action == "tailscale-down":
                real = type(hw).tailscale_status
                hw.tailscale_status = lambda: {**real(hw), "running": False, "state": "Stopped"}
            else:
                hw.__dict__.pop("tailscale_status", None)
            st.network.refresh()
            st.bus.publish("network", st.network.public_status())
            response = JSONResponse({"ok": True, "simulated": action})
        await response(scope, None, send)


def wrap(app, port: int):
    return IsolateCookies(AllowStudioFraming(NetworkSim(app)), port)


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
