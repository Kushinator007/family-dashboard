"""Browser tests: start the dev server (production app + dev tools, demo data in a
throwaway database) on a free localhost port and drive it with Playwright. Skipped when requirements-e2e.txt isn't installed.

Browser: Playwright's own Chromium if installed, else Chrome, else Edge.
Force one with FF_BROWSER_CHANNEL=chrome|msedge|chromium.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

playwright_api = pytest.importorskip("playwright.sync_api", reason="pip install -r requirements-e2e.txt")

ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url():
    port = _free_port()
    import tempfile
    data = tempfile.mkdtemp(prefix="fd-e2e-")
    env = dict(os.environ, DASHBOARD_DB=os.path.join(data, "dashboard.db"))
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.dev.server:app", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/healthz", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("app did not start")
    yield url
    proc.terminate()
    proc.wait(10)


@pytest.fixture(scope="session")
def browser():
    forced = os.environ.get("FF_BROWSER_CHANNEL")
    channels = [None if forced == "chromium" else forced] if forced else [None, "chrome", "msedge"]
    with playwright_api.sync_playwright() as p:
        last = None
        for ch in channels:
            try:
                b = p.chromium.launch(channel=ch) if ch else p.chromium.launch()
                break
            except Exception as exc:  # noqa: BLE001
                last = exc
        else:
            pytest.skip(f"no Chromium available: {last}")
        yield b
        b.close()


@pytest.fixture
def context(browser):
    ctx = browser.new_context(locale="en-US", timezone_id="America/New_York",
                              viewport={"width": 1600, "height": 1000})
    yield ctx
    ctx.close()


@pytest.fixture
def page(context):
    return context.new_page()


@pytest.fixture(autouse=True)
def reset_hardware(base_url):
    req = urllib.request.Request(base_url + "/dev/api/hardware/reset", method="POST")
    urllib.request.urlopen(req).read()
    yield


def hw(base_url) -> dict:
    import json
    return json.loads(urllib.request.urlopen(base_url + "/dev/api/hardware").read())
