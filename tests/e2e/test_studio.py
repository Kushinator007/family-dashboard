"""Studio, design directions and the scalable-clock proposal."""
import datetime as dt
import json
import urllib.request

import pytest

NINE_41 = dt.datetime(2026, 12, 15, 9, 41, 0)


@pytest.mark.parametrize("w,h", [(800, 480), (1024, 600), (1280, 720), (1920, 1080), (600, 1024), (390, 844)])
def test_clock_proposal_fits_on_one_line_everywhere(context, base_url, w, h):
    page = context.new_page()
    page.set_viewport_size({"width": w, "height": h})
    page.clock.install(time=NINE_41)
    page.goto(base_url + "/dev/proposals/clock")
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [w, h]
    box = page.locator("#clock").bounding_box()
    line = page.evaluate("parseFloat(getComputedStyle(document.getElementById('clock')).lineHeight)")
    assert box["height"] <= line * 1.05, "clock wrapped onto two lines"
    assert box["x"] >= 0 and box["x"] + box["width"] <= w


def test_clock_proposal_matches_production_at_target_size(context, base_url):
    sizes = []
    for path in ("/display", "/dev/proposals/clock"):
        page = context.new_page()
        page.set_viewport_size({"width": 1024, "height": 600})
        page.goto(base_url + path)
        sizes.append(page.evaluate("[clock, date].map(e => parseFloat(getComputedStyle(e).fontSize))"))
    assert sizes[0] == [180, 44]
    assert sizes[1] == pytest.approx([180, 44], abs=0.1)


def test_studio_shows_production_with_labels(page, base_url):
    page.goto(base_url + "/dev/studio")
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_function("document.getElementById('sframe').dataset.src === '/display'")
    assert page.inner_text("#screenkind").startswith("PRODUCTION")
    page.frame_locator("#sframe").locator("#clock").wait_for()
    page.select_option("#screensrc", "proposal")
    assert page.inner_text("#screenkind").startswith("PROPOSAL")
    page.frame_locator("#sframe").locator("h1#clock").wait_for()
    page.click("[data-orient=portrait]")
    assert page.inner_text("#screeninfo").startswith("600 × 1024")


def test_directions_page_renders(page, base_url):
    page.goto(base_url + "/dev/directions")
    assert page.locator("h1").inner_text() == "Design directions"


def _reference_running() -> bool:
    try:
        with open(__import__("app.dev.reference", fromlist=["CREDS"]).CREDS) as f:
            port = json.load(f)["port"]
        urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
        return True
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not _reference_running(), reason="reference not running (python scripts/dev.py --reference)")
def test_studio_drives_the_reference(page, base_url):
    page.goto(base_url + "/dev/studio")
    page.evaluate("localStorage.clear()")
    page.reload()
    page.select_option("#screensrc", "ref")
    screen = page.frame_locator("#sframe")
    screen.locator(".scene").first.wait_for(timeout=15000)
    page.wait_for_selector("#scene option", state="attached")
    analog = page.locator("#scene option", has_text="Analog clock").get_attribute("value")
    page.select_option("#scene", analog)
    screen.locator(".scene.clock.analog").wait_for(timeout=10000)
    page.click("[data-dir=b-dark]")
    page.wait_for_timeout(1500)
    assert screen.locator("html").get_attribute("data-theme") == "dark" or \
        screen.locator("[data-theme=dark]").count() > 0
    page.click("[data-dir=a]")
    page.click("#back")
