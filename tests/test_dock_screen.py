"""The wall screen's dock and the phone's Screen pages (docs/DESIGN.md)."""
from app import db, messages, modes, settings, tasks
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_dock_on_every_screen_with_all_modes(users):
    with kiosk_client() as k:
        for mode in ["dashboard", "clock", "reminders", "messages", "notes", "calendar", "health"]:
            with db.get_conn() as conn:
                modes.set_mode(conn, mode)
            html = k.get("/display").text
            assert 'id="dock"' in html and "dock-on" in html, mode
            for key in modes.DOCK:
                assert f'"mode": "{key}"' in html


def test_dock_hidden_in_theater_by_default_and_by_setting(users):
    with kiosk_client() as k:
        with db.get_conn() as conn:
            modes.set_mode(conn, "photo")
        assert "dock-off" in k.get("/display").text
        with db.get_conn() as conn:
            settings.put(conn, dock="show")
        assert "dock-on" in k.get("/display").text
        with db.get_conn() as conn:
            settings.put(conn, dock="hide")
            modes.set_mode(conn, "dashboard")
        html = k.get("/display").text
        assert "dock-off" in html and 'id="dock-peek"' in html


def test_dock_tap_switches_mode(users):
    with kiosk_client() as k:
        r = k.post("/display/mode", data={"mode": "clock"})
        assert r.status_code == 204 and r.headers["hx-refresh"] == "true"
    with db.get_conn() as conn:
        assert modes.current(conn) == "clock"


def test_dock_tap_refused_from_lan_and_other_origins(users):
    with phone_client() as c:
        assert c.post("/display/mode", data={"mode": "clock"}, follow_redirects=False).status_code == 303
    with kiosk_client() as k:
        r = k.post("/display/mode", data={"mode": "clock"}, headers={"X-Dashboard-Via": "lan"}, follow_redirects=False)
        assert r.status_code == 303
        r = k.post("/display/mode", data={"mode": "clock"}, headers={"Origin": "http://evil.example"},
                   follow_redirects=False)
        assert r.status_code == 303
    with db.get_conn() as conn:
        assert modes.current(conn) == "dashboard"


def test_reminders_and_messages_modes_render(users):
    with db.get_conn() as conn:
        tasks.create(conn, "Water the plants", "", None, None, None)
        messages.create(conn, "Back by 8", "banner", "24", None, "Sam")
        modes.set_mode(conn, "reminders")
    with kiosk_client() as k:
        assert "Water the plants" in k.get("/display").text
        assert "Water the plants" in k.get("/display/reminders").text
        with db.get_conn() as conn:
            modes.set_mode(conn, "messages")
        assert "Back by 8" in k.get("/display").text
        assert "Back by 8" in k.get("/display/messages").text


def test_phone_screen_pages(users):
    with phone_client() as c:
        login(c)
        assert c.get("/", follow_redirects=False).headers["location"] == "/screen"
        page = c.get("/screen").text
        assert "On the screen now" in page and 'href="/screen/clock"' in page
        page = c.get("/screen/clock").text
        assert "Start" in page and "Not showing" in page
        r = c.post("/screen-mode", data={"mode": "clock", "back": "/screen/clock", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"] == "/screen/clock?saved=1"
        assert "Stop" in c.get("/screen/clock").text
        r = c.post("/screen-mode", data={"mode": "dashboard", "back": "https://evil.example", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"] == "/settings?saved=1"
    with db.get_conn() as conn:
        assert modes.current(conn) == "dashboard"


def test_screen_pages_need_login(users):
    with phone_client() as c:
        assert c.get("/screen", follow_redirects=False).headers["location"] == "/login"
        assert c.get("/screen/clock", follow_redirects=False).headers["location"] == "/login"


def test_screen_mode_requires_csrf(users):
    with phone_client() as c:
        login(c)
        c.post("/screen-mode", data={"mode": "clock", "back": "/screen", "csrf_token": "wrong"})
    with db.get_conn() as conn:
        assert modes.current(conn) == "dashboard"


def test_screen_options_whitelist_and_csrf(users):
    with phone_client() as c:
        login(c)
        r = c.post("/screen/options", data={"dock": "hide", "photo_minutes": "0.5", "units": "C", "back": "/screen/photo",
                                            "csrf_token": csrf(c)}, follow_redirects=False)
        assert r.headers["location"] == "/screen/photo?saved=1"
        c.post("/screen/options", data={"dock": "show", "csrf_token": "wrong"})
        c.post("/screen/options", data={"dock": "bogus", "csrf_token": csrf(c)})
    with db.get_conn() as conn:
        s = settings.get_all(conn)
    assert s["dock"] == "hide" and s["photo_minutes"] == "0.5" and s["units"] == "F"
