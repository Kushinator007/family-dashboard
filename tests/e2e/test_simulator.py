"""The dev touchscreen simulator, phone preview and gallery, driving the real app."""
from tests.e2e.conftest import hw


def frame_size(page):
    return page.frame_locator("#frame").locator("html").evaluate("() => [innerWidth, innerHeight]")


def open_sim(page, base_url):
    page.goto(base_url + "/dev/simulator")
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_function("document.getElementById('raw').textContent.length > 0")


def test_resolution_presets_set_the_real_viewport(page, base_url):
    open_sim(page, base_url)
    for value, expected in [("800x480", [800, 480]), ("1280x720", [1280, 720]),
                            ("1920x1080", [1920, 1080]), ("1024x600", [1024, 600])]:
        page.select_option("#preset", value)
        page.wait_for_timeout(150)
        assert frame_size(page) == expected
    assert not page.locator("#customsize").is_visible()


def test_custom_size_and_portrait(page, base_url):
    open_sim(page, base_url)
    page.select_option("#preset", "custom")
    page.fill("#cw", "1100")
    page.fill("#ch", "700")
    page.wait_for_timeout(150)
    assert frame_size(page) == [1100, 700]
    page.click("[data-orient=portrait]")
    page.wait_for_function("document.getElementById('sizeinfo').textContent.startsWith('Viewport 700')")
    assert frame_size(page) == [700, 1100]
    assert hw(base_url)["display"]["orientation"] == "portrait"


def test_brightness_dims_the_panel(page, base_url):
    open_sim(page, base_url)
    page.fill("#brightness", "30")
    page.wait_for_function("getComputedStyle(document.getElementById('dim')).opacity > 0.5")
    assert hw(base_url)["display"]["brightness_pct"] == 30


def test_screen_sleep_and_tap_to_wake(page, base_url):
    open_sim(page, base_url)
    page.click("#sleep")
    page.wait_for_selector("#off", state="visible")
    assert hw(base_url)["display"]["power"] == "off"
    page.click("#off")
    page.wait_for_selector("#off", state="hidden")
    assert hw(base_url)["display"]["power"] == "on"


def test_wifi_disconnect_and_rejoin(page, base_url):
    open_sim(page, base_url)
    page.uncheck("[data-path='wifi.connected']")
    page.wait_for_function("!document.querySelector(\"[data-path='internet']\").checked")
    s = hw(base_url)
    assert s["wifi"]["connected"] is False and s["internet"] is False
    page.check("[data-path=wifi_next_connect_fails]")
    page.fill("#wifipw", "secret")
    page.click("#join")
    page.wait_for_function("document.getElementById('joinresult').textContent.startsWith('Failed')")
    page.click("#join")
    page.wait_for_function("document.getElementById('joinresult').textContent.startsWith('Joined')")
    assert hw(base_url)["internet"] is True


def test_low_storage_and_hot_cpu_are_settable(page, base_url):
    open_sim(page, base_url)
    page.fill("[data-path=storage_free_gb]", "0.4")
    page.fill("[data-path=cpu_temp_c]", "82")
    page.locator("[data-path=cpu_temp_c]").blur()
    page.wait_for_timeout(300)
    s = hw(base_url)
    assert s["storage_free_gb"] == 0.4 and s["cpu_temp_c"] == 82


def test_simulated_reboot_and_shutdown(page, base_url):
    open_sim(page, base_url)
    page.click("[data-power=reboot]")
    page.wait_for_selector("#powernotice", state="visible")
    assert "Rebooting" in page.inner_text("#powertext")
    page.wait_for_selector("#powernotice", state="hidden", timeout=8000)
    page.click("[data-power=shutdown]")
    page.wait_for_selector("text=Shut down (simulated)")
    page.click("[data-power=power_on]")
    page.wait_for_selector("#powernotice", state="hidden")


def test_touch_indicator_on_tap(page, base_url):
    open_sim(page, base_url)
    box = page.locator("#frame").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_selector(".touch")


def test_clean_mode_hides_all_dev_controls(page, base_url):
    open_sim(page, base_url)
    page.click("#clean")
    assert not page.locator("#controls").is_visible()
    assert not page.locator(".devbar").is_visible()
    assert "clean=1" in page.url
    page.keyboard.press("Escape")
    assert page.locator("#controls").is_visible()


def test_state_is_shared_between_windows(context, base_url):
    sim = context.new_page()
    open_sim(sim, base_url)
    home = context.new_page()
    home.goto(base_url + "/dev")
    sim.fill("#brightness", "40")
    home.wait_for_selector("text=40% brightness", timeout=5000)


def test_phone_preview_sizes(page, base_url):
    page.goto(base_url + "/dev/phone")
    size = lambda: page.frame_locator("#phoneframe").locator("html").evaluate("() => innerWidth")  # noqa: E731
    assert size() == 390 - 24  # iPhone width minus the 12px frame border each side
    page.select_option("#phonepreset", "820x1180")
    page.wait_for_timeout(100)
    assert size() == 820 - 24


def test_gallery_renders_every_production_view(page, base_url):
    page.goto(base_url + "/dev/gallery")
    frames = page.locator(".tile:not(.missing) iframe")
    assert frames.count() == 10
    expect = ["#clock"] * 4 + ["form[action='/login']", "#tasks, main", "main", "main", "main", "main"]
    for i, sel in enumerate(expect):
        frames.nth(i).scroll_into_view_if_needed()
        page.frame_locator(".tile:not(.missing) iframe").nth(i).locator(sel).first.wait_for(timeout=10000)
    titles = page.locator(".tile:not(.missing) figcaption a").all_inner_texts()
    assert "Reminders" in titles and "Status page" in titles
