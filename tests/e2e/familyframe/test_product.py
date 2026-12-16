"""End-to-end product workflows on the FamilyFrame product candidate (real display + real phone app, see conftest).

Workstation only: simulated hardware, throwaway data, 127.0.0.1. These say nothing about Raspberry Pi performance.
"""
from __future__ import annotations

import io
import re
import tarfile
import time
import urllib.request

import pytest
from playwright.sync_api import expect

from .conftest import ADMIN, MEMBER, Api, display, phone


def _jpeg(color=(200, 60, 40)) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (1200, 800), color).save(buf, "JPEG", quality=85)
    return buf.getvalue()


def _show(api: Api, name: str, scene_type: str, config: dict) -> int:
    api.call("POST", "/api/scenes", {"name": name, "type": scene_type, "config": config})
    sid = next(s["id"] for s in api.call("GET", "/api/scenes") if s["name"] == name)
    api.call("POST", "/api/program/show", {"scene_id": sid, "minutes": 30})
    return sid


# ---------------------------------------------------------------- shared household content
def test_two_phones_and_the_display_share_one_list(browser, ff, admin):
    """Everyone sees the same content: an item added on one phone appears live on the other phone and the frame."""
    lid = admin.call("POST", "/api/lists", {"name": "Shared shopping", "kind": "shopping"})["id"]
    _show(admin, "List only", "dashboard", {"layout": "clock-agenda", "widgets": {
        "main": {"type": "checklist", "config": {"list_id": lid}}, "side1": {"type": "clock"}}})
    dctx, screen = display(browser, ff)
    a, b = phone(browser, ff, ADMIN), phone(browser, ff, MEMBER)
    pa, pb = a.new_page(), b.new_page()
    for p in (pa, pb):
        p.goto(f"{ff.url}/app/#/lists/{lid}")
    for p in (pa, pb):
        expect(p.get_by_role("heading", name="Shared shopping")).to_be_visible(timeout=15000)
    pa.get_by_label("New item").fill("Oat milk")
    pa.get_by_role("button", name="Add").click()
    expect(pa.get_by_label("Tick Oat milk")).to_be_visible(timeout=10000)
    expect(pb.get_by_label("Tick Oat milk")).to_be_visible(timeout=10000)        # second phone, no reload
    expect(screen.get_by_role("button", name="Oat milk")).to_be_visible(timeout=10000)
    screen.get_by_role("button", name="Oat milk").click()                         # ticked on the touchscreen
    expect(pb.get_by_label("Untick Oat milk")).to_be_visible(timeout=10000)
    expect(pa.get_by_label("Untick Oat milk")).to_be_visible(timeout=10000)
    assert not screen.errors
    for c in (a, b, dctx):
        c.close()


def test_photo_upload_from_a_phone_reaches_the_slideshow(browser, ff, member):
    before = len(member.call("GET", "/api/slideshow")["items"])
    ctx = phone(browser, ff, MEMBER)
    page = ctx.new_page()
    page.goto(f"{ff.url}/app/#/photos")
    page.locator("input[type=file]").set_input_files({"name": "beach.jpg", "mimeType": "image/jpeg", "buffer": _jpeg()})
    for _ in range(100):
        if len(member.call("GET", "/api/slideshow")["items"]) == before + 1:
            break
        time.sleep(0.2)
    items = member.call("GET", "/api/slideshow")["items"]
    assert len(items) == before + 1
    newest = max(items, key=lambda i: i["id"])
    # the frame shows exactly that photo when a phone asks for it
    dctx, screen = display(browser, ff)
    member.call("POST", "/api/display/command", {"action": "show-photo", "photo_id": newest["id"]})
    member.call("POST", "/api/program/show", {"scene_id": next(s["id"] for s in member.call("GET", "/api/scenes")
                                                               if s["type"] == "photo"), "minutes": 5})
    expect(screen.locator(f"img[src='{newest['url']}']").first).to_be_attached(timeout=15000)
    ctx.close(), dctx.close()


def test_calendar_event_from_a_phone_shows_on_the_frame(browser, ff, member):
    from datetime import date, timedelta
    day = (date.today() + timedelta(days=1)).isoformat()
    member.call("POST", "/api/calendar/events", {"title": "Piano lesson", "all_day": False,
                                                 "start_local": f"{day}T16:00", "end_local": f"{day}T17:00"})
    _show(member, "Agenda check", "calendar", {"view": "agenda"})
    dctx, screen = display(browser, ff)
    expect(screen.get_by_text("Piano lesson")).to_be_visible(timeout=15000)
    dctx.close()


# ---------------------------------------------------------------- customisation, preview, scheduling
def test_dashboard_built_on_a_phone_with_live_preview(browser, ff):
    """Pick a preset layout, assign widgets, change a tile's look, see it in the phone's preview, save, show it."""
    ctx = phone(browser, ff, ADMIN)
    page = ctx.new_page()
    page.goto(f"{ff.url}/app/#/frame/scene/new")
    page.get_by_role("button", name=re.compile("Dashboard")).first.click()
    page.get_by_label("Name").fill("Kitchen board")
    page.get_by_role("button", name="Clock & events").click()
    page.get_by_label("Widget for Side (top)").select_option("weather")
    page.get_by_role("radio", name="Colour").first.click()
    preview = page.frame_locator("iframe")
    expect(preview.locator(".w-weather")).to_be_visible(timeout=15000)          # unsaved draft already in the preview
    expect(preview.locator(".look-tint .w-weather")).to_have_count(1)
    page.get_by_role("button", name="Save").click()
    api = Api(ff.url, ADMIN)
    scene = next(s for s in api.call("GET", "/api/scenes") if s["name"] == "Kitchen board")
    assert scene["config"]["layout"] == "clock-agenda"
    assert scene["config"]["widgets"]["side1"]["type"] == "weather"
    assert scene["config"]["widgets"]["side1"]["look"] == "tint"
    api.call("POST", "/api/program/show", {"scene_id": scene["id"], "minutes": 10})
    dctx, screen = display(browser, ff)
    expect(screen.locator(".look-tint .w-weather")).to_be_visible(timeout=15000)
    expect(screen.locator(".wtemp")).to_have_text("41°")
    # the Frame page preview follows what the frame reports
    page.goto(f"{ff.url}/app/#/frame")
    expect(page.frame_locator("iframe").locator(".look-tint .w-weather")).to_be_visible(timeout=15000)
    ctx.close(), dctx.close()


def test_preview_is_read_only_and_needs_a_session(browser, ff, admin):
    """The preview uses the phone's session, sends no heartbeat (the frame's status is untouched) and shows nothing
    to a browser that isn't signed in."""
    dctx, screen = display(browser, ff)
    time.sleep(1.5)
    before = admin.call("GET", "/api/program")["display"]
    ctx = phone(browser, ff, ADMIN)
    page = ctx.new_page()
    page.set_viewport_size({"width": 300, "height": 500})
    page.goto(f"{ff.url}/display?preview")
    page.wait_for_selector(".scene-wrap", timeout=15000)
    time.sleep(2)
    after = admin.call("GET", "/api/program")["display"]
    assert (after["width"], after["height"]) == (before["width"], before["height"]) == (1024, 600)
    anon = browser.new_context().new_page()
    anon.goto(f"{ff.url}/display?preview")
    expect(anon.get_by_text("Open the app to see a preview.")).to_be_visible(timeout=15000)
    anon.context.close(), ctx.close(), dctx.close()


def test_schedule_and_rotation_drive_the_frame(browser, ff, admin):
    clock = next(s["id"] for s in admin.call("GET", "/api/scenes") if s["type"] == "clock")
    cal = next(s["id"] for s in admin.call("GET", "/api/scenes") if s["type"] == "calendar")
    admin.call("DELETE", "/api/program/override")
    for s in admin.call("GET", "/api/schedules"):
        admin.call("PUT", f"/api/schedules/{s['id']}", {**{k: s[k] for k in ("name", "days", "start_time", "end_time",
                                                           "scenes", "night", "brightness")}, "enabled": False})
    # rotation: two screens, 10 seconds each
    admin.call("PUT", "/api/program/default", {"scenes": [{"scene_id": clock, "seconds": 10}, {"scene_id": cal, "seconds": 10}]})
    dctx, screen = display(browser, ff)
    seen = set()
    for _ in range(30):
        seen.add(admin.call("GET", "/api/program")["display"]["scene_id"])
        if {clock, cal} <= seen:
            break
        time.sleep(1)
    assert {clock, cal} <= seen
    # a schedule covering every day, all day, wins over the rotation and can dim (night)
    night = next(s["id"] for s in admin.call("GET", "/api/scenes") if s["name"] == "Night clock")
    sid = admin.call("POST", "/api/schedules", {"name": "All day test", "enabled": True, "days": 127,
                                                "start_time": "00:00", "end_time": "00:00",
                                                "scenes": [{"scene_id": night, "seconds": 0}], "night": True,
                                                "brightness": None})["id"]
    expect(screen.locator(".scene-wrap")).to_have_count(1)
    for _ in range(30):
        if admin.call("GET", "/api/program")["display"]["scene_id"] == night:
            break
        time.sleep(0.5)
    assert admin.call("GET", "/api/program")["program"]["night"] is True
    assert admin.call("GET", "/api/program")["display"]["scene_id"] == night
    admin.call("DELETE", f"/api/schedules/{sid}")
    dctx.close()


def test_widget_appearance_is_validated(admin):
    bad = {"layout": "split", "widgets": {"main": {"type": "clock", "look": "neon"}}}
    assert admin.status("POST", "/api/scenes", {"name": "Bad", "type": "dashboard", "config": bad}) == 422
    bad = {"layout": "split", "widgets": {"main": {"type": "clock", "size": "xxl"}}}
    assert admin.status("POST", "/api/scenes", {"name": "Bad", "type": "dashboard", "config": bad}) == 422


# ---------------------------------------------------------------- connectivity and offline
def test_display_keeps_running_through_network_failures(browser, ff):
    """Simulated only (the instance's mock hardware): Wi-Fi down, internet out, Tailscale off, then recovery."""
    dctx, screen = display(browser, ff)
    status = screen.locator(".status")

    def mock(action):
        urllib.request.urlopen(urllib.request.Request(f"{ff.url}/dev/mock/{action}", method="POST")).read()

    mock("internet-down")
    expect(status).to_contain_text("No internet", timeout=15000)
    mock("internet-up")
    mock("tailscale-down")
    expect(status).to_contain_text("Phones can't connect", timeout=15000)
    mock("tailscale-up")
    mock("wifi-down")
    expect(status).to_contain_text("Offline", timeout=15000)
    expect(screen.locator(".scene-wrap")).to_be_visible()
    mock("wifi-up")
    expect(status).to_have_count(0, timeout=20000)
    assert not screen.errors
    dctx.close()


def test_display_survives_a_backend_restart_without_an_error_page(browser, ff, admin):
    """The app stopping (update, crash) leaves the last screen up with a discreet badge; it recovers by itself.
    Data written before the restart is still there afterwards."""
    admin.call("POST", "/api/notes", {"kind": "sticky", "title": "", "body": "Survives restarts", "color": "yellow", "on_display": True})
    dctx, screen = display(browser, ff)
    ff.stop()
    expect(screen.locator(".status")).to_contain_text("Reconnecting", timeout=30000)
    expect(screen.locator(".scene-wrap")).to_be_visible()
    ff.start()
    expect(screen.locator(".status")).to_have_count(0, timeout=40000)
    assert any(n["body"] == "Survives restarts" for n in Api(ff.url, ADMIN).call("GET", "/api/notes"))
    assert not screen.errors
    dctx.close()


# ---------------------------------------------------------------- backup and restore
def test_backup_and_restore_round_trip(ff):
    api = Api(ff.url, ADMIN)
    api.call("POST", "/api/notes", {"kind": "sticky", "title": "", "body": "Before backup", "color": "blue", "on_display": True})
    tar_bytes = api.call("GET", "/api/backup/download?photos=originals")
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
        assert any(n.endswith(".db") for n in t.getnames())
    api.call("POST", "/api/notes", {"kind": "sticky", "title": "", "body": "After backup", "color": "pink", "on_display": True})
    api.call("POST", "/api/backup/restore", raw=tar_bytes, ctype="application/x-tar")
    ff.restart()                                     # simulated hardware: the restore is applied at the next start
    bodies = {n["body"] for n in Api(ff.url, ADMIN).call("GET", "/api/notes")}
    assert "Before backup" in bodies and "After backup" not in bodies


# ---------------------------------------------------------------- access restrictions
def test_access_restrictions(ff, member):
    anon = Api(ff.url)
    assert anon.status("GET", "/api/notes") == 401
    assert anon.status("GET", "/api/photos/memories") == 401
    assert anon.status("GET", "/api/weather") == 401
    # a household phone can't do admin things, can't pretend to be the display, and needs the CSRF token
    assert member.status("GET", "/api/backup/download") == 403
    assert member.status("PATCH", "/api/settings", {"timezone": "UTC"}) == 403
    assert member.status("POST", "/api/display/heartbeat", {"scene_id": 1}) == 403
    assert member.status("POST", "/api/notes", {"kind": "sticky", "body": "x"}, csrf=False) == 403
    assert member.status("POST", "/api/network/connect", {"ssid": "x", "password": "y"}) == 403


# ---------------------------------------------------------------- touchscreen Wi-Fi (simulated hardware only)
def test_touchscreen_wifi_flows(browser, ff):
    """Scan, wrong password, join an open network, reconnect to a saved one without retyping, forget, out of range.
    The instance's mock hardware stands in for NetworkManager: nothing here proves the Pi's Wi-Fi works."""
    dctx, screen = display(browser, ff)
    screen.mouse.click(512, 300)
    screen.get_by_role("button", name="Wi-Fi").click()
    nets = screen.locator(".nets")
    expect(nets.get_by_role("button", name=re.compile("Neighbors-2.4"))).to_be_visible(timeout=20000)

    def pick(name):
        nets.locator("button.net").filter(has=screen.locator(".ssid", has_text=re.compile(f"^{re.escape(name)}$"))).click()

    # wrong password: a clear message, still on the password page
    pick("Neighbors-2.4")
    for _ in range(9):
        screen.locator("button.key", has_text=re.compile("^a$", re.I)).first.click()
    screen.get_by_role("button", name="Connect").click()
    expect(screen.locator(".err")).to_contain_text("password was not accepted", timeout=20000)
    screen.get_by_role("button", name="Back").click()
    # an open network connects straight away and is then saved
    pick("CoffeeShop Guest")
    expect(screen.locator(".current")).to_contain_text("Connected to CoffeeShop Guest", timeout=20000)
    # the saved home network reconnects without asking for its password
    pick("Maple Street")
    expect(screen.locator(".current")).to_contain_text("Connected to Maple Street", timeout=20000)
    expect(screen.get_by_label("Wi-Fi password")).to_have_count(0)
    # forget the guest network from the touchscreen
    screen.get_by_label("Forget CoffeeShop Guest").click()
    screen.get_by_role("button", name="Forget", exact=True).click()
    row = nets.locator("li", has_text="CoffeeShop Guest")
    expect(row.get_by_label("Forget CoffeeShop Guest")).to_have_count(0, timeout=20000)
    # out of range
    pick("Weak Signal Net")
    for _ in range(9):
        screen.locator("button.key", has_text=re.compile("^a$", re.I)).first.click()
    screen.get_by_role("button", name="Connect").click()
    expect(screen.locator(".err")).to_contain_text("did not respond", timeout=20000)
    assert not screen.errors
    dctx.close()


def test_phones_cannot_change_wifi(member):
    assert member.status("POST", "/api/network/forget", {"ssid": "Maple Street"}) == 403
    assert member.status("GET", "/api/network/scan") == 403
