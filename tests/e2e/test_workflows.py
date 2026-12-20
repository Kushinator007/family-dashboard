"""End-to-end workflows of today's production app, phone and display side by side.

These are the parity baseline: any replacement UI (decision I4) must pass the same workflows.
Phone and kiosk are separate browser contexts; the kiosk's timers are fast-forwarded with
Playwright's clock instead of waiting for htmx's 30 s refresh, so nothing is reloaded by hand.
"""
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

import pytest

from app.dev import demo

ROOT = Path(__file__).resolve().parents[2]


def phone_login(browser, base_url, name="Sam"):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US")
    p = ctx.new_page()
    p.goto(base_url + "/login")
    p.select_option("select[name=name]", name)
    p.fill("input[name=password]", demo.DEMO_PASSWORD)
    p.click("button[type=submit]")
    p.wait_for_url("**/screen")          # phones land on the Screen page since v0.11
    p.goto(base_url + "/tasks")
    return ctx, p


def submit(page, selector):
    with page.expect_navigation():
        page.click(selector)


def demo_state(base_url, name):
    req = urllib.request.Request(f"{base_url}/dev/api/production/{name}", method="POST")
    urllib.request.urlopen(req).read()


@pytest.fixture
def few_reminders(base_url):
    """The kiosk lists at most 8 open reminders (production finding P-2), and the demo data has more;
    start from the empty demo state so a new reminder is visible, and restore the demo data after."""
    demo_state(base_url, "state/empty")
    yield
    demo_state(base_url, "reset")


def kiosk(browser, base_url):
    ctx = browser.new_context(viewport={"width": 1024, "height": 600}, locale="en-US",
                              timezone_id="America/New_York")
    p = ctx.new_page()
    p.clock.install()
    p.goto(base_url + "/display")
    return ctx, p


def open_tile(screen, key, mode):
    """Home (v0.12+) is tiles; a tap switches the screen's mode, and the page follows within one 10 s poll."""
    screen.locator(f".card-{key}").click()
    screen.clock.run_for(11_000)
    screen.wait_for_function(f"document.body.dataset.mode === '{mode}'")


def test_reminder_from_phone_to_display_and_back(browser, base_url, few_reminders):
    title = f"Pick up parcel {uuid.uuid4().hex[:6]}"
    pctx, phone = phone_login(browser, base_url)
    kctx, screen = kiosk(browser, base_url)
    try:
        assert screen.locator(".card-reminders li", has_text=title).count() == 0
        phone.fill("form[action='/tasks'] input[name=title]", title)
        submit(phone, "form[action='/tasks'] button[type=submit]")
        open_tile(screen, "reminders", "reminders")        # tap the Reminders tile on Home
        row = screen.locator("#remlist li", has_text=title)
        row.wait_for()
        row.locator("button.check").click()               # ticked on the touchscreen
        screen.clock.run_for(31_000)                      # the list's own refresh, no reload
        screen.locator("#remlist li.done", has_text=title).wait_for()
        phone.reload()
        assert phone.locator("li.done", has_text=title).count() == 1
    finally:
        pctx.close()
        kctx.close()


def test_photo_from_phone_appears_on_display(browser, base_url, tmp_path):
    from PIL import Image
    img = tmp_path / "beach.jpg"
    Image.new("RGB", (1600, 1000), (40, 120, 200)).save(img, "JPEG")
    kctx, screen = kiosk(browser, base_url)
    pctx, phone = phone_login(browser, base_url)
    try:
        before = {p["url"] for p in screen.evaluate("fetch('/display/photos.json').then(r => r.json())")["photos"]}
        phone.goto(base_url + "/photos")
        phone.set_input_files("input[name=files]", str(img))
        submit(phone, "form.add button[type=submit]")
        after = screen.evaluate("fetch('/display/photos.json').then(r => r.json())")["photos"]
        new = [p["url"] for p in after if p["url"] not in before]
        assert len(new) == 1
        open_tile(screen, "photos", "photo")              # the camera tile opens Theater
        shown = "document.querySelector('.bg.on, #bg-a.on, #bg-b.on')?.style.backgroundImage || ''"
        seen = []
        for _ in range(2 * len(after) + 2):               # rotate one photo at a time until it is on screen
            prev = screen.evaluate(shown)
            screen.clock.run_for(5 * 60 * 1000)          # the longest interval; demo data uses 1 min
            try:                                          # fetch + decode run asynchronously after the tick
                screen.wait_for_function(f"({shown}) !== {json.dumps(prev)}", timeout=5000)
            except Exception:  # noqa: BLE001 - one photo only, or same photo again
                pass
            seen.append(screen.evaluate(shown))
            if new[0] in seen[-1]:
                break
        assert new[0] in seen[-1], seen
    finally:
        pctx.close()
        kctx.close()


def test_phone_cannot_use_kiosk_actions_or_pages_without_login(browser, base_url):
    ctx = browser.new_context()
    p = ctx.new_page()
    try:
        for path in ("/tasks", "/calendar", "/photos", "/settings", "/admin"):
            p.goto(base_url + path)
            assert p.url.endswith("/login"), path
    finally:
        ctx.close()


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start(db_path, port):
    env = dict(os.environ, DASHBOARD_DB=str(db_path))
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.dev.server:app", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)
            return proc
        except OSError:
            time.sleep(0.1)
    proc.kill()
    pytest.fail("app did not start")


def test_restart_keeps_everything(browser):
    data = Path(tempfile.mkdtemp(prefix="fd-restart-"))
    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    title = f"Survives restart {uuid.uuid4().hex[:6]}"
    proc = _start(data / "dashboard.db", port)
    try:
        demo_state(url, "state/empty")
        pctx, phone = phone_login(browser, url)
        phone.fill("form[action='/tasks'] input[name=title]", title)
        submit(phone, "form[action='/tasks'] button[type=submit]")
        proc.terminate()
        proc.wait(10)
        proc = _start(data / "dashboard.db", port)          # same database, new process
        phone.reload()                                      # the phone's session survived too
        assert phone.url.endswith("/tasks") and phone.locator("li", has_text=title).count() == 1
        kctx, screen = kiosk(browser, url)
        assert screen.locator(".card-reminders li", has_text=title).count() == 1
        pctx.close()
        kctx.close()
    finally:
        proc.terminate()
        proc.wait(10)
