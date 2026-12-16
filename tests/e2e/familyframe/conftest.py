"""Browser tests for the FamilyFrame product candidate: the original FamilyFrame app with the proposed changes
(`.reference/familyframe-fixes`, docs/proposals/patches/familyframe-product.patch), driven through its real
display and phone app.

Each test session starts its own throwaway instance (fresh data folder, demo content, simulated hardware) on a free
127.0.0.1 port through scripts/reference_serve.py, the same entry point the dev studio uses. Nothing touches the dev
studio's instances, the workstation's network or the Pi. Skipped when the fixes copy isn't prepared
(`python scripts/reference.py prepare-fixes`).
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / ".reference" / "familyframe-fixes"
VPY = ROOT / ".reference" / "familyframe" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
ADMIN = {"username": "demo", "password": "demo-frame-e2e", "display_name": "Demo Admin"}
MEMBER = {"username": "phone2", "password": "demo-phone-e2e", "display_name": "Second phone", "role": "member"}

PREPARED = (SRC / "frontend" / "dist" / "display.html").exists() and VPY.exists()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Instance:
    """One throwaway FamilyFrame backend. `restart()` keeps its data folder (persistence tests)."""

    def __init__(self) -> None:
        self.data = Path(tempfile.mkdtemp(prefix="ff-product-e2e-"))
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        env = dict(os.environ, FF_ENV="dev", FF_DEMO="1", FF_HARDWARE="mock", FF_HOST="127.0.0.1",
                   FF_PORT=str(self.port), FF_DATA_DIR=str(self.data), FF_FRONTEND_DIR=str(SRC / "frontend" / "dist"),
                   PYTHONPATH=str(SRC / "backend"), PYTHONUNBUFFERED="1")
        self.log = open(self.data.parent / f"{self.data.name}.log", "a")
        self.proc = subprocess.Popen([str(VPY), str(ROOT / "scripts" / "reference_serve.py")], cwd=SRC / "backend",
                                     env=env, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(300):
            if self.proc.poll() is not None:
                raise RuntimeError(f"FamilyFrame exited early; see {self.log.name}")
            try:
                urllib.request.urlopen(self.url + "/api/health", timeout=1).read()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("FamilyFrame did not start")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.log.close()

    def restart(self) -> None:
        self.stop()
        self.start()


class Api:
    """A phone's API session (cookie jar + CSRF token), for test set-up and checks."""

    def __init__(self, base: str, creds: dict | None = None) -> None:
        import http.cookiejar
        self.base, self.csrf = base, ""
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        if creds:
            self.csrf = self.call("POST", "/api/auth/login", {k: creds[k] for k in ("username", "password")})["csrf"]

    def call(self, method: str, path: str, body=None, raw: bytes | None = None, csrf: bool = True, ctype="application/json"):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", ctype)
        if method != "GET" and csrf:
            req.add_header("X-CSRF-Token", self.csrf)
        with self.op.open(req, timeout=60) as r:
            body = r.read()
            return json.loads(body) if body and r.headers.get_content_type() == "application/json" else body

    def status(self, method: str, path: str, body=None, csrf: bool = True) -> int:
        try:
            self.call(method, path, body, csrf=csrf)
            return 200
        except urllib.error.HTTPError as e:
            return e.code


@pytest.fixture(scope="session")
def ff():
    if not PREPARED:
        pytest.skip("FamilyFrame fixes copy not prepared (python scripts/reference.py prepare-fixes)")
    inst = Instance()
    inst.start()
    code = json.loads(urllib.request.urlopen(inst.url + "/dev/display-token").read())["setup_code"]
    Api(inst.url).call("POST", "/api/setup/admin", {"setup_code": code, **ADMIN}, csrf=False)
    Api(inst.url, ADMIN).call("POST", "/api/users", MEMBER)
    yield inst
    inst.stop()
    shutil.rmtree(inst.data, ignore_errors=True)


@pytest.fixture
def admin(ff) -> Api:
    return Api(ff.url, ADMIN)


@pytest.fixture
def member(ff) -> Api:
    return Api(ff.url, MEMBER)


@pytest.fixture(autouse=True)
def reset_hardware():
    """Overrides tests/e2e/conftest.py's fixture: these tests don't use the production dev server."""
    yield


def phone(browser, ff, creds: dict):
    """A signed-in phone: its own browser context (cookies) at phone size."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US", timezone_id="America/New_York")
    r = ctx.request.post(ff.url + "/api/auth/login", data={k: creds[k] for k in ("username", "password")})
    assert r.ok, r.text()
    return ctx


def display(browser, ff):
    """The frame's own screen: /display from 127.0.0.1 at the target resolution 1024 x 600."""
    ctx = browser.new_context(viewport={"width": 1024, "height": 600}, locale="en-US", timezone_id="America/New_York")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(ff.url + "/display")
    page.wait_for_selector(".scene-wrap", timeout=20000)
    page.errors = errors  # type: ignore[attr-defined]
    return ctx, page
