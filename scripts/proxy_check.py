"""Check the real Caddy configuration in front of the real app, on loopback only (workstation, dev).

    python scripts/proxy_check.py               # needs Caddy: .devtools/caddy/bin/caddy(.exe) or on PATH
    python scripts/proxy_check.py --s1-demo     # also show finding S1 against the original on 8100

What it does, without touching any network setting:
  * copies deploy/caddy/Caddyfile and changes ONLY addresses: every site gets a high port and
    binds 127.0.0.1 (`default_bind`), the upstream points at a throw-away app, the local CA lives
    in a temp folder; every directive that matters (header_up, remote_ip, tls internal, redir)
    is kept verbatim. The script fails if the Caddyfile no longer has the expected shape.
  * runs the app exactly as the systemd unit does (uvicorn app.main:app, same flags) on a temp
    database with one synthetic user, then an echo app on the same port to see raw headers.
  * sends requests a phone could send, including forged headers, and checks the outcome.

The Pi's real Caddy and app are never contacted.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CADDYFILE = ROOT / "deploy" / "caddy" / "Caddyfile"
UNIT = ROOT / "deploy" / "systemd" / "family-dashboard.service"
VPY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
HOST = "famdash.local"
PASSWORD = "proxy-check-only"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port: int, timeout: float = 20) -> None:
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise RuntimeError(f"nothing listening on 127.0.0.1:{port}")


def find_caddy() -> str | None:
    for p in (ROOT / ".devtools/caddy/bin/caddy.exe", ROOT / ".devtools/caddy/bin/caddy"):
        if p.exists():
            return str(p)
    return shutil.which("caddy")


def loopback_caddyfile(src: str, ports: dict, data: Path, extra: str = "") -> str:
    """Same configuration, loopback addresses. Each substitution must match exactly once."""
    subs = [
        ("{\n\tskip_install_trust\n}",
         f"{{\n\tskip_install_trust\n\tdefault_bind 127.0.0.1\n\tadmin off\n\tstorage file_system {data.as_posix()}\n"
         f"\thttp_port {ports['http']}\n\thttps_port {ports['https']}\n}}"),
        (f"http://{HOST} {{", f"http://{HOST}:{ports['http']} {{"),
        (f"https://{HOST} {{", f"https://{HOST}:{ports['https']} {{"),
        (f"redir https://{HOST}{{uri}}", f"redir https://{HOST}:{ports['https']}{{uri}}"),
        ("http://:8090 {", f"http://:{ports['admin']} {{"),
        ("root * /var/lib/caddy/.local/share/caddy/pki/authorities/local",
         f"root * {(data / 'pki/authorities/local').as_posix()}"),
    ]
    out = src.replace("\r\n", "\n")
    for old, new in subs:
        if out.count(old) != 1:
            raise SystemExit(f"Caddyfile changed shape; update scripts/proxy_check.py (looked for {old!r})")
        out = out.replace(old, new)
    n = out.count("reverse_proxy 127.0.0.1:8000")
    if n != 2:
        raise SystemExit("Caddyfile changed shape: expected two reverse_proxy 127.0.0.1:8000")
    return out.replace("reverse_proxy 127.0.0.1:8000", f"reverse_proxy 127.0.0.1:{ports['app']}") + extra


class TLS(http.client.HTTPSConnection):
    """HTTPS to 127.0.0.1 with SNI and Host famdash.local (no DNS or hosts-file change needed)."""

    def connect(self):
        sock = socket.create_connection(("127.0.0.1", self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=HOST)


def request(port: int, method: str, path: str, *, tls: ssl.SSLContext | None = None, headers=None,
            body: str | None = None, host: str = HOST):
    conn = (TLS(HOST, port, context=tls, timeout=10) if tls
            else http.client.HTTPConnection("127.0.0.1", port, timeout=10))
    h = {"Host": f"{host}:{port}", **(headers or {})}
    if body is not None:
        h.setdefault("Content-Type", "application/x-www-form-urlencoded")
    conn.request(method, path, body=body, headers=h)
    r = conn.getresponse()
    data = r.read().decode("utf-8", "replace")
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.headers.get_all("set-cookie") or [], data)
    conn.close()
    return out


# ---------------------------------------------------------------- backends
class Echo(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"client": self.client_address[0],
                           "headers": [[k.lower(), v] for k, v in self.headers.items()]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def start_app(port: int, workdir: Path) -> subprocess.Popen:
    db_path = workdir / "dashboard.db"
    env = dict(os.environ, DASHBOARD_DB=str(db_path), PYTHONPATH=str(ROOT))
    setup = ("from app import db, auth\n"
             "db.migrate()\n"
             "with db.get_conn() as c:\n"
             f"    c.execute(\"INSERT INTO users (name, role, password_hash) VALUES ('Parent', 'family', ?)\", (auth.hash_password({PASSWORD!r}),))\n"
             f"    c.execute(\"INSERT INTO users (name, role, password_hash) VALUES ('Boss', 'admin', ?)\", (auth.hash_password({PASSWORD!r}),))\n")
    subprocess.run([str(VPY), "-c", setup], env=env, check=True, cwd=ROOT)
    exec_start = next(l for l in UNIT.read_text().splitlines() if l.startswith("ExecStart="))
    args = exec_start.split("uvicorn", 1)[1].split()                       # same flags as on the Pi
    args = [str(port) if a == "8000" else a for a in args]
    assert "127.0.0.1" in args and "app.main:app" in args, exec_start
    return subprocess.Popen([str(VPY), "-m", "uvicorn", *args], env=env, cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- checks
class Results:
    def __init__(self):
        self.rows = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append((name, ok, detail))
        print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))

    @property
    def ok(self) -> bool:
        return all(ok for _, ok, _ in self.rows)


def run(caddy: str, s1_demo: bool) -> Results:
    res = Results()
    work = Path(tempfile.mkdtemp(prefix="ff-proxy-"))
    data = work / "caddy-data"
    ports = {k: free_port() for k in ("http", "https", "admin", "app", "s1")}
    extra = ""
    if s1_demo:
        extra = (f"\n# proxy_check.py only: the original FamilyFrame behind the same kind of site (finding S1)\n"
                 f"https://{HOST}:{ports['s1']} {{\n\ttls internal\n\treverse_proxy 127.0.0.1:8100 {{\n"
                 f"\t\theader_up X-Dashboard-Via lan\n\t}}\n}}\n")
    cfg = work / "Caddyfile"
    cfg.write_text(loopback_caddyfile(CADDYFILE.read_text(), ports, data, extra))
    print(f"Caddy config (loopback copy of deploy/caddy/Caddyfile): {cfg}")
    env = dict(os.environ, XDG_DATA_HOME=str(work / "xdg"), XDG_CONFIG_HOME=str(work / "xdg"), HOME=str(work))
    caddy_p = subprocess.Popen([caddy, "run", "--config", str(cfg), "--adapter", "caddyfile"], env=env,
                               stdout=subprocess.DEVNULL, stderr=open(work / "caddy.log", "w"))
    procs = [caddy_p]
    try:
        wait_port(ports["https"])
        root = data / "pki/authorities/local/root.crt"
        for _ in range(50):
            if root.exists():
                break
            time.sleep(0.2)
        tls = ssl.create_default_context(cafile=str(root))      # real verification against Caddy's local CA
        lan = dict(tls=tls)
        P = ports["https"]

        # 1. raw headers as the backend receives them (echo app on the upstream port)
        print("Headers that reach the app through the LAN site:")
        echo = ThreadingHTTPServer(("127.0.0.1", ports["app"]), Echo)
        threading.Thread(target=echo.serve_forever, daemon=True).start()
        forged = {"X-Dashboard-Via": "tailnet", "X-Forwarded-For": "100.100.1.1",
                  "X-Real-IP": "127.0.0.1", "X-Forwarded-Proto": "http"}
        st, _, _, body = request(P, "GET", "/echo", headers=forged, **lan)
        got = json.loads(body)["headers"]
        via = [v for k, v in got if k == "x-dashboard-via"]
        xff = [v for k, v in got if k == "x-forwarded-for"]
        res.check("forged X-Dashboard-Via: tailnet arrives as exactly one 'lan'", via == ["lan"], f"got {via}")
        res.check("forged X-Forwarded-For is replaced by the real client address", xff == ["127.0.0.1"], f"got {xff}")
        proto = [v for k, v in got if k == "x-forwarded-proto"]
        res.check("X-Forwarded-Proto set by Caddy to https", proto == ["https"], f"got {proto}")
        echo.shutdown()
        echo.server_close()

        # 2. the real app, started like the systemd unit
        print("The app behind Caddy (same uvicorn flags as deploy/systemd):")
        app_p = start_app(ports["app"], work)
        procs.append(app_p)
        wait_port(ports["app"])
        st, _, _, page = request(ports["app"], "GET", "/display", host="127.0.0.1")
        res.check("direct 127.0.0.1 without the header is the kiosk (only possible on the Pi itself)",
                  st == 200 and 'id="clock"' in page, f"HTTP {st}")
        for name, h in (("no extra header", {}), ("forged X-Dashboard-Via: tailnet", {"X-Dashboard-Via": "tailnet"}),
                        ("forged X-Forwarded-For: 127.0.0.1", {"X-Forwarded-For": "127.0.0.1"}),
                        ("Origin http://127.0.0.1", {"Origin": "http://127.0.0.1"})):
            st, hd, _, _ = request(P, "GET", "/display", headers=h, **lan)
            res.check(f"phone via Caddy is not the kiosk: {name}", st == 303 and hd.get("location") == "/login",
                      f"HTTP {st} -> {hd.get('location')}")
        st, hd, _, _ = request(P, "POST", "/api/v1/display/ping", **lan)
        res.check("phone cannot fake the watchdog heartbeat", st in (303, 401, 403), f"HTTP {st}")
        st, hd, _, _ = request(P, "GET", "/tasks", **lan)
        res.check("phone without a session is sent to /login", st == 303 and hd.get("location") == "/login", f"HTTP {st}")
        st, hd, cookies, _ = request(P, "POST", "/login", body=f"name=Parent&password={PASSWORD}", **lan)
        sess = next((c for c in cookies if c.startswith("fd_session=")), "")
        res.check("login over Caddy HTTPS works", st == 303 and bool(sess), f"HTTP {st}")
        flags = sess.lower()
        res.check("session cookie is Secure, HttpOnly, SameSite=Lax",
                  "secure" in flags and "httponly" in flags and "samesite=lax" in flags, sess.split(";", 1)[-1].strip())
        cookie = {"Cookie": sess.split(";", 1)[0]}
        st, _, _, page = request(P, "GET", "/tasks", headers=cookie, **lan)
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', page)
        res.check("signed-in phone sees reminders", st == 200 and bool(csrf), f"HTTP {st}")
        # production answers a bad CSRF token by sending the phone to /login (check_csrf -> LoginRequired)
        for label, body in (("without CSRF token", "title=Forged"), ("with a wrong CSRF token", "title=Forged&csrf_token=wrong")):
            st, hd, _, _ = request(P, "POST", "/tasks", headers=cookie, body=body, **lan)
            res.check(f"state change {label} is refused", st == 303 and hd.get("location") == "/login",
                      f"HTTP {st} -> {hd.get('location')}")
        st, _, _, page = request(P, "GET", "/tasks", headers=cookie, **lan)
        res.check("nothing was created by the refused requests", st == 200 and "Forged" not in page)
        st, _, _, _ = request(P, "POST", "/tasks", headers=cookie, body=f"title=Milk&csrf_token={csrf.group(1)}", **lan)
        res.check("state change with the session's CSRF token works", st == 303, f"HTTP {st}")
        st, hd, _, _ = request(P, "GET", "/admin", headers=cookie, **lan)
        res.check("family member on the LAN cannot open /admin", st != 200, f"HTTP {st}")
        st, _, cookies, _ = request(P, "POST", "/login", body=f"name=Boss&password={PASSWORD}", **lan)
        boss = {"Cookie": next(c for c in cookies if c.startswith("fd_session=")).split(";", 1)[0]}
        st, _, _, _ = request(P, "GET", "/admin", headers={**boss, "X-Dashboard-Via": "tailnet"}, **lan)
        res.check("even the admin account cannot open /admin from the LAN site (forged tailnet header)",
                  st != 200, f"HTTP {st}")
        st, _, _, body = request(ports["admin"], "GET", "/admin", headers=boss)
        res.check("admin site answers 403 to a non-Tailscale address", st == 403 and "Forbidden" in body, f"HTTP {st}")
        st, hd, _, _ = request(ports["http"], "GET", "/tasks")
        res.check("plain HTTP redirects to HTTPS", st in (301, 302, 307, 308)
                  and hd.get("location", "").startswith(f"https://{HOST}:{P}/"), hd.get("location", ""))
        st, hd, _, _ = request(ports["http"], "GET", "/ca.crt")
        res.check("plain HTTP serves only the CA certificate", st == 200
                  and hd.get("content-type") == "application/x-x509-ca-cert", f"HTTP {st}")
        want = root.read_bytes()
        st, hd, _, body = request(ports["http"], "GET", "/ca.crt")
        res.check("http /ca.crt is exactly the active CA file", st == 200 and body.encode() == want.decode().encode(), f"HTTP {st}")
        st, hd, _, body = request(P, "GET", "/ca.crt", **lan)
        res.check("https /ca.crt (Safari's upgrade) serves the same CA, not the app's 404", st == 200
                  and hd.get("content-type") == "application/x-x509-ca-cert" and body.encode() == want.decode().encode(),
                  f"HTTP {st} {hd.get('content-type')}")
        try:
            request(P, "GET", "/tasks", tls=ssl.create_default_context())
            res.check("HTTPS certificate is from the local CA (untrusted elsewhere)", False)
        except ssl.SSLError:
            res.check("HTTPS certificate is from the local CA (untrusted elsewhere)", True)

        if s1_demo:
            print("Finding S1: the original FamilyFrame behind the same site (informational):")
            try:
                st, _, _, body = request(ports["s1"], "GET", "/dev/display-token", **lan)
                leaked = st == 200 and "token" in body
                print(f"  {'CONFIRMED' if leaked else 'not reproduced'}: a phone through Caddy "
                      f"{'receives' if leaked else 'does not receive'} the kiosk's display token (HTTP {st}). "
                      "The original trusts every 127.0.0.1 client; fix S1 before integrating its auth.")
            except OSError as e:
                print(f"  skipped: original not reachable on 8100 ({e})")
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--s1-demo", action="store_true", help="also proxy the original on 8100 to show finding S1")
    args = ap.parse_args(argv)
    caddy = find_caddy()
    if not caddy:
        print("Caddy not found. Put the official binary in .devtools/caddy/bin/ (git-ignored) or on PATH.")
        return 2
    res = run(caddy, args.s1_demo)
    print("RESULT", "PASS" if res.ok else "FAIL")
    return 0 if res.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
