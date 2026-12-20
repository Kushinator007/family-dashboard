"""The real kiosk page (/display) in a real browser."""
import datetime as dt

import pytest

NINE_41 = dt.datetime(2026, 12, 15, 9, 41, 0)


def open_display(context, base_url, w=1024, h=600):
    page = context.new_page()
    page.set_viewport_size({"width": w, "height": h})
    page.clock.install(time=NINE_41)
    page.goto(base_url + "/display")
    return page


def clock_text(page):
    """Home draws a 24-hour clock with SVG digits (Anton's design rounds 5-6); the time is its aria-label."""
    page.wait_for_function("document.getElementById('clock').getAttribute('aria-label') !== 'time'")
    return page.locator("#clock").get_attribute("aria-label")


def test_shows_local_time_and_date(context, base_url):
    page = open_display(context, base_url)
    assert clock_text(page) == "09:41"
    assert page.locator("#date").inner_text() == "Tuesday, December 15"


def test_clock_advances(context, base_url):
    page = open_display(context, base_url)
    page.clock.run_for(60_000)
    assert clock_text(page) == "09:42"


def test_clock_keeps_running_offline(context, base_url):
    page = open_display(context, base_url)
    context.set_offline(True)
    page.clock.run_for(5 * 60_000)
    assert clock_text(page) == "09:46"
    context.set_offline(False)


def test_reloads_itself_hourly(context, base_url):
    page = open_display(context, base_url)
    page.evaluate("window.__marker = 1")
    with page.expect_navigation():
        page.clock.run_for(60 * 60_000 + 1000)
    assert page.evaluate("window.__marker") is None


# 800x480 used to overflow (finding P-1); Anton's tile Home (v0.12+) fits, so it is an ordinary case now.
SIZES = [(800, 480), (1024, 600), (1280, 720), (1920, 1080), (600, 1024)]


@pytest.mark.parametrize("w,h", SIZES)
def test_fits_display_presets_without_scrolling(context, base_url, w, h):
    page = open_display(context, base_url, w, h)
    sizes = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
    assert sizes == [w, h]
    box = page.locator("#clock").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= w
    assert box["y"] >= 0 and box["y"] + box["height"] <= h


def test_display_page_has_no_dev_tooling(context, base_url):
    page = open_display(context, base_url)
    assert page.locator("text=SIMULATED").count() == 0
    assert page.evaluate("typeof window.Dev") == "undefined"
