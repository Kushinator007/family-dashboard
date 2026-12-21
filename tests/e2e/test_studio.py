"""Studio, design directions and the responsive-display proposal."""
import datetime as dt
import json
import urllib.request

import pytest

NINE_41 = dt.datetime(2026, 12, 15, 9, 41, 0)


@pytest.mark.parametrize("w,h", [(800, 480), (1024, 600), (1280, 720), (1920, 1080), (600, 1024)])
def test_display_proposal_fits_every_size(context, base_url, w, h):
    page = context.new_page()
    page.set_viewport_size({"width": w, "height": h})
    page.clock.install(time=NINE_41)
    page.goto(base_url + "/dev/proposals/display")
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [w, h]
    for sel in ("#clock", "#date", "#tasks h2"):
        box = page.locator(sel).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= w, sel
        assert box["y"] >= 0 and box["y"] + box["height"] <= h, sel
    line = page.evaluate("parseFloat(getComputedStyle(document.getElementById('clock')).lineHeight)")
    assert page.locator("#clock").bounding_box()["height"] <= line * 1.05, "clock wrapped onto two lines"


@pytest.mark.xfail(strict=True, reason="Dev-only and obsolete: /dev/proposals/display still renders the pre-v0.12 "
                   "display.html, while production Home is the tile layout (modes/family.html). Finding P-1 it "
                   "proposed to fix is resolved in production (800x480 test passes). Retire the proposal.")
def test_display_proposal_identical_to_production_at_target_size(context, base_url):
    """At 1024 x 600 every element is where production puts it, at the same size."""
    measure = """[...document.querySelectorAll('#clock, #date, .card, .card li, .card h2, .w-list')]
                 .map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height,
                 getComputedStyle(e).fontSize].map(v => typeof v === 'number' ? Math.round(v * 10) / 10 : v); })"""
    out = []
    for path in ("/display", "/dev/proposals/display"):
        page = context.new_page()
        page.set_viewport_size({"width": 1024, "height": 600})
        page.clock.install(time=NINE_41)
        page.goto(base_url + path)
        page.wait_for_timeout(300)
        out.append(page.evaluate(measure))
    assert len(out[0]) > 10
    assert out[0] == out[1]


def _fresh_studio(page, base_url):
    page.goto(base_url + "/dev/studio")
    page.evaluate("localStorage.clear()")
    page.reload()


def test_studio_shows_production_with_labels(page, base_url):
    _fresh_studio(page, base_url)
    page.wait_for_function("document.getElementById('sframe').dataset.src === '/display'")
    assert page.inner_text("#screenkind").startswith("PRODUCTION")
    page.frame_locator("#sframe").locator("#clock").wait_for()
    page.check("input[name=screensrc][value=proposal]")
    assert page.inner_text("#screenkind").startswith("PROPOSAL")
    page.wait_for_function("document.getElementById('sframe').dataset.src === '/dev/proposals/display'")
    page.frame_locator("#sframe").locator("#clock").wait_for()
    page.click("[data-orient=portrait]")
    assert page.inner_text("#screeninfo").startswith("600 × 1024")


def test_studio_forces_production_states_and_phone_pages(page, base_url):
    _fresh_studio(page, base_url)
    screen = page.frame_locator("#sframe")
    screen.locator(".card-reminders li").first.wait_for()
    page.click("[data-state=night-on]")
    screen.locator("#night:not([hidden])").wait_for(state="attached", timeout=10000)
    page.click("[data-state=night-off]")
    page.click("[data-state=alert]")
    screen.locator(".alert-overlay").wait_for(timeout=10000)
    page.click("[data-state=alerts-clear]")
    phone = page.frame_locator("#pframe")
    phone.locator("text=Call the plumber").first.wait_for()        # signed in as Alex on /tasks
    page.select_option("#phonepage", "/calendar")
    phone.locator("text=Dentist").first.wait_for()   # tomorrow 09:30: always upcoming (School concert ends at 20:00 today)
    page.click("#prodreset")
    page.wait_for_timeout(500)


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
    _fresh_studio(page, base_url)
    page.check("input[name=screensrc][value=ref]")
    screen = page.frame_locator("#sframe")
    screen.locator(".scene").first.wait_for(timeout=15000)
    page.wait_for_selector("#scene option", state="attached")
    analog = page.locator("#scene option", has_text="Analog clock").get_attribute("value")
    page.select_option("#scene", analog)
    screen.locator(".scene.clock.analog").wait_for(timeout=10000)
    page.wait_for_function("document.getElementById('refnow').textContent.includes('forced by you')", timeout=10000)
    for layout in ("Family noticeboard", "Everything"):        # review scenes exist for every layout
        assert page.locator("#scene option", has_text=layout).count() >= 1
    noticeboard = page.locator("#scene option", has_text="Layout: Family noticeboard").get_attribute("value")
    page.select_option("#scene", noticeboard)
    screen.locator(".layout-noticeboard").wait_for(timeout=10000)
    page.select_option("[data-app=ui_scale]", "0.9")
    page.select_option("[data-app=ui_scale]", "1")
    page.click("[data-dir=b-dark]")
    screen.locator("[data-theme=dark]").first.wait_for(state="attached", timeout=10000)
    page.click("#refreset")
    page.wait_for_timeout(800)


def _fixes_running() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:8101/api/health", timeout=1)
        return True
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (_reference_running() and _fixes_running()),
                    reason="original and fixes copy not running (python scripts/dev.py --reference)")
def test_studio_compares_original_and_fixes_on_the_same_screen(page, base_url):
    page.add_init_script("localStorage.clear()")
    page.goto(base_url + "/dev/studio")
    page.check("input[name=screensrc][value=compare]")
    page.wait_for_function("document.getElementById('sframe2').src.includes(':8101')")
    assert page.is_visible("#sbezel2")
    page.wait_for_selector("#scene option", state="attached")
    target = page.eval_on_selector_all("#scene option", "o => o.find(x => x.textContent.includes('Noticeboard')).value")
    page.select_option("#scene", target)
    page.wait_for_function("""async () => {
        const get = t => fetch('/dev/api/reference?target=' + t).then(r => r.json());
        const [a, b] = await Promise.all([get('ref'), get('fixes')]);
        return a.now.source === 'override' && b.now.source === 'override';
    }""", timeout=15000)
    page.click("#back")
    page.wait_for_function("""async () => {
        const get = t => fetch('/dev/api/reference?target=' + t).then(r => r.json());
        const [a, b] = await Promise.all([get('ref'), get('fixes')]);
        return a.now.source !== 'override' && b.now.source !== 'override';
    }""", timeout=15000)
