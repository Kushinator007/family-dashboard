"""The wall screen's dock and the phone's Screen pages (docs/DESIGN.md)."""
from app import db, messages, modes, settings, tasks
from tests.test_app import csrf, kiosk_client, login, phone_client


def test_dock_on_every_screen_with_all_modes(users):
    with kiosk_client() as k:
        for mode in ["clock", "reminders", "messages", "notes", "calendar", "health"]:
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
            modes.set_mode(conn, "clock")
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
        assert "Wall screen" in page and 'href="/screen/clock"' in page
        page = c.get("/screen/clock").text
        assert "Start" in page and "Not on the wall screen" in page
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


def test_home_is_family_cards(users):
    with kiosk_client() as k:
        html = k.get("/display").text
    assert "familymode" in html and 'data-mode="dashboard"' in html and 'data-reload="300"' in html


def test_clock_mode_world_clocks_and_tools(users):
    with db.get_conn() as conn:
        modes.set_mode(conn, "clock")
    with kiosk_client() as k:
        html = k.get("/display").text
        for city, tz in [("Milan", "Europe/Rome"), ("Pittsburgh", "America/New_York"), ("St Petersburg", "Europe/Moscow")]:
            assert city in html and f'data-tz="{tz}"' in html
        st = k.post("/display/clock", data={"action": "timer", "minutes": "5"}).json()
        assert 299 <= st["timer_left"] <= 300
        st = k.post("/display/clock", data={"action": "sw-start"}).json()
        assert st["sw_running"]
        st = k.post("/display/clock", data={"action": "sw-pause"}).json()
        assert not st["sw_running"] and st["sw_elapsed"] >= 0
        assert k.post("/display/clock", data={"action": "rm"}).status_code == 400
        assert k.get("/display/clock/state.json").json()["timer_end"]
    with phone_client() as c:
        assert c.post("/display/clock", data={"action": "timer-cancel"}, follow_redirects=False).status_code == 303
        assert c.get("/display/clock/state.json", follow_redirects=False).status_code == 303


def test_phone_clock_controls_need_csrf(users):
    with phone_client() as c:
        login(c)
        c.post("/screen/clock/control", data={"action": "timer", "minutes": "10", "csrf_token": "wrong"})
        with db.get_conn() as conn:
            from app import clocktools
            assert clocktools.state(conn)["timer_end"] is None
        r = c.post("/screen/clock/control", data={"action": "timer", "minutes": "10", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"] == "/screen/clock?saved=1"
        assert "left" in c.get("/screen/clock").text
        with db.get_conn() as conn:
            assert clocktools.state(conn)["timer_left"] > 590


def test_calendar_mode_split(users):
    with db.get_conn() as conn:
        modes.set_mode(conn, "calendar")
    with kiosk_client() as k:
        html = k.get("/display").text
    assert "cal-month" in html and "cal-today" in html


def test_phone_home_has_tiles_and_no_tab_bar(users):
    with phone_client() as c:
        login(c)
        page = c.get("/screen").text
        assert 'class="tabs"' not in page and 'href="/settings"' in page and "Settings &amp; admin" in page
        assert '<a class="back" href="/screen/reminders">' in c.get("/tasks").text
        settings_page = c.get("/settings").text
        assert 'name="dock"' in settings_page and "Home screen" in settings_page
        r = c.post("/screen/options", data={"dock": "show", "back": "/settings", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"] == "/settings?saved=1#dock"


def test_weather_page_saves_only_weather(users, monkeypatch):
    from app import weather
    monkeypatch.setattr(weather, "geocode", lambda place: {"place": "Pittsburgh, PA", "lat": "40.4", "lon": "-80"})
    monkeypatch.setattr(weather, "refresh", lambda conn: None)
    with phone_client() as c:
        login(c)
        assert 'href="/weather"' in c.get("/screen").text
        assert 'name="place"' in c.get("/weather").text and 'name="place"' not in c.get("/settings").text
        r = c.post("/settings", data={"section": "weather", "place": "Pittsburgh", "units": "C", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"].startswith("/weather?saved=1")
        c.post("/settings", data={"section": "weather", "place": "Nowhere", "csrf_token": "wrong"})
    with db.get_conn() as conn:
        s = settings.get_all(conn)
    assert s["weather_place"] == "Pittsburgh, PA" and s["units"] == "C" and s["night_start"] == "22:00"


def test_night_section_keeps_weather_and_photos(users):
    with db.get_conn() as conn:
        settings.put(conn, weather_place="Town", photo_minutes="0.5")
    with phone_client() as c:
        login(c)
        c.post("/settings", data={"section": "night", "night_start": "21:00", "night_end": "06:00", "csrf_token": csrf(c)})
    with db.get_conn() as conn:
        s = settings.get_all(conn)
    assert s["night_start"] == "21:00" and s["weather_place"] == "Town" and s["photo_minutes"] == "0.5"


def test_notes_tile_makes_notes_and_lists_and_messages_page(users):
    with phone_client() as c:
        login(c)
        page = c.get("/screen/notes").text
        assert 'action="/notes"' in page and 'action="/lists"' in page
        c.post("/notes", data={"body": "Hello", "color": "yellow", "csrf_token": csrf(c)})
        c.post("/lists", data={"name": "Groceries", "kind": "shopping", "color": "sage", "csrf_token": csrf(c)})
        page = c.get("/screen/notes").text
        assert "Sticky notes (1)" in page and "Lists (1)" in page
        msgs = c.get("/messages").text
        assert 'action="/messages"' in msgs and "New list" not in msgs
        assert 'action="/messages"' not in c.get("/lists").text


def _photo_ids(n):
    from app import photos
    with db.get_conn() as conn:
        return [conn.execute("INSERT INTO photos (filename, width, height) VALUES (?, 10, 10)", (f"p{i}.jpg",)).lastrowid
                for i in range(n)]


def test_theater_page_static_and_slideshow(users):
    from app import photos
    a, b, c3 = _photo_ids(3)
    with phone_client() as c:
        login(c)
        page = c.get("/screen/photo").text
        assert "Home screen photo" not in page and 'name="album" value="theater"' in page and "30 sec" in page
        tok = csrf(c)
        c.post("/screen/photo", data={"action": "home", "photo_id": b, "csrf_token": tok})
        c.post("/screen/photo", data={"action": "slide", "photo_id": a, "csrf_token": tok})
        c.post("/screen/photo", data={"action": "slide", "photo_id": c3, "csrf_token": tok})
        c.post("/screen/options", data={"photo_minutes": "0.5", "back": "/screen/photo", "csrf_token": tok})
        with db.get_conn() as conn:
            # Round 5: Home has no photo card, so the old "home" action does nothing.
            assert photos.album_ids(conn, "background") == [] and photos.album_ids(conn, "theater") == [a, c3]
            assert settings.get_all(conn)["photo_minutes"] == "0.5"
        c.post("/screen/photo", data={"action": "static", "photo_id": c3, "csrf_token": tok})
        c.post("/screen/photo", data={"action": "static", "photo_id": a, "csrf_token": "wrong"})
    with db.get_conn() as conn:
        s = settings.get_all(conn)
        assert s["theater_style"] == "static" and photos.album_ids(conn, "theater")[0] == c3
    with kiosk_client() as k:
        assert [p["url"] for p in k.get("/display/photos.json?album=theater").json()["photos"]] == ["/media/photos/p2.jpg"]


def test_theme_preset_applies_to_phone_and_wall(users):
    with phone_client() as c:
        login(c)
        page = c.get("/settings").text
        assert 'class="theme-black"' in page and "Background colour" in page and 'value="slate"' in page
        r = c.post("/screen/options", data={"theme": "slate", "back": "/settings#look", "csrf_token": csrf(c)},
                   follow_redirects=False)
        assert r.headers["location"] == "/settings?saved=1#look"
        assert 'class="theme-slate"' in c.get("/screen").text
        c.post("/screen/options", data={"theme": "neon", "back": "/settings#look", "csrf_token": csrf(c)})
        c.post("/screen/options", data={"theme": "forest", "back": "/settings#look", "csrf_token": "wrong"})
    with db.get_conn() as conn:
        assert settings.get_all(conn)["theme"] == "slate"
    with kiosk_client() as k:
        assert "theme-slate" in k.get("/display").text


def test_theme_css_covers_every_preset():
    from pathlib import Path
    css = Path("app/static/display.css").read_text() + Path("app/static/mobile.css").read_text()
    for key, (_label, bg, card) in settings.THEMES.items():
        assert f"theme-{key}" in css and bg in css and card in css


def test_home_has_no_photo_card_and_old_layout_migrates(users):
    import json
    from app import widgets
    assert "photo" not in widgets.WIDGETS and widgets.SLOTS == 7
    with db.get_conn() as conn:
        settings.put(conn, family_layout=json.dumps(["photo", "clock", "agenda", "weather", "notes", "health", "month"]))
        assert widgets.layout(conn) == widgets.DEFAULT_LAYOUT
        settings.put(conn, family_layout=json.dumps(["clock", "agenda", "weather", "notes", "health", "month"]))
        assert widgets.layout(conn) == widgets.DEFAULT_LAYOUT
    with kiosk_client() as k:
        html = k.get("/display").text
        assert 'data-fmt="digits"' in html and 'id="hd0"' in html and 'HRS' not in html and 'card-photo ' not in html and "slot-0" in html


def test_home_round6_tiles_are_buttons_and_no_dock(users):
    from app import widgets
    assert widgets.DEFAULT_LAYOUT == ["clock", "agenda", "weather", "notes", "reminders", "health", "photos"]
    with kiosk_client() as k:
        with db.get_conn() as conn:
            modes.set_mode(conn, "dashboard")
        html = k.get("/display").text
        assert 'id="dock"' not in html and "dock-off" in html
        for target in ["clock", "calendar", "notes", "reminders", "health", "photo"]:
            assert f'hx-vals=\'{{"mode": "{target}"}}\'' in html, target
        assert "slot-6" in html and "card-photos" in html


def test_clock_screen_has_three_views_and_five_cities(users):
    with kiosk_client() as k:
        with db.get_conn() as conn:
            modes.set_mode(conn, "clock")
        html = k.get("/display").text
        for v in ["time", "analog", "world"]:
            assert f'data-view="{v}"' in html
        for city in ["Milan", "Pittsburgh", "St Petersburg", "Ericeira", "Okinawa"]:
            assert city in html
        assert 'data-fmt="digits"' in html and 'id="dock"' in html


def test_static_files_are_versioned_and_revalidated(users):
    with kiosk_client() as k:
        html = k.get("/display").text
        assert 'src="/static/clock.js?v=' in html and 'href="/static/modes.css?v=' in html
        assert k.get("/static/modes.css").headers["cache-control"] == "no-cache"
        assert "w-icon" in html and '<span class="lbl">Photos</span>' not in html
