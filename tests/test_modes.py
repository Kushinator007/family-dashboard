from fastapi.testclient import TestClient

from app import db, modes, settings
from app.main import app
from tests.test_admin import add_admin, admin_client, fake_summary
from tests.test_app import kiosk_client, login, phone_client


def admin_token(c):
    return c.get("/admin").text.split('name="csrf_token" value="')[1].split('"')[0]


def test_default_is_dashboard(users):
    with kiosk_client() as k:
        assert k.get("/display/mode.json").json() == {"mode": "dashboard"}
        assert 'data-mode="dashboard"' in k.get("/display").text


def test_admin_switches_mode_and_screen_follows(users, monkeypatch):
    from app import admin
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with admin_client() as c:
        login(c, "Anton", "adminpass1")
        r = c.post("/admin/mode", data={"mode": "clock", "csrf_token": admin_token(c)}, follow_redirects=False)
        assert r.headers["location"] == "/admin?done=mode"
        assert "Clock" in c.get("/admin").text
    with kiosk_client() as k:
        assert k.get("/display/mode.json").json() == {"mode": "clock"}
        html = k.get("/display").text
        assert 'data-mode="clock"' in html and "coming soon" in html
        assert 'id="alerts"' in html and 'id="night"' in html and "/static/mode.js" in html


def test_bad_mode_falls_back(users, monkeypatch):
    from app import admin
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with admin_client() as c:
        login(c, "Anton", "adminpass1")
        c.post("/admin/mode", data={"mode": "disco", "csrf_token": admin_token(c)})
    with kiosk_client() as k:
        assert k.get("/display/mode.json").json() == {"mode": "dashboard"}


def test_family_cannot_switch(users):
    with TestClient(app, client=("100.64.1.2", 5), headers={"X-Dashboard-Via": "tailnet"}) as c:
        login(c)  # Mom is family
        r = c.post("/admin/mode", data={"mode": "clock", "csrf_token": "x"}, follow_redirects=False)
        assert r.headers["location"] == "/login"
    with phone_client() as c:
        login(c)
        assert c.post("/admin/mode", data={"mode": "clock"}, follow_redirects=False).status_code == 303
    with db.get_conn() as conn:
        assert settings.get_all(conn)["screen_mode"] == "dashboard"


def test_every_mode_renders(users):
    for key in modes.MODES:
        with db.get_conn() as conn:
            modes.set_mode(conn, key)
        with kiosk_client() as k:
            r = k.get("/display")
            assert r.status_code == 200 and f'data-mode="{key}"' in r.text


def test_full_screen_mode_returns_to_dashboard_after_30_min(users):
    with db.get_conn() as conn:
        modes.set_mode(conn, "clock", now=1000)
        assert modes.current(conn, now=1000 + 29 * 60) == "clock"
        assert modes.current(conn, now=1000 + 30 * 60) == "dashboard"
        assert settings.get_all(conn)["screen_mode"] == "dashboard"


def test_set_color(users):
    import pytest
    from app import manage
    manage.main(["set-color", "Mom", "orange"])
    with db.get_conn() as conn:
        assert conn.execute("SELECT color FROM users WHERE name='Mom'").fetchone()[0] == "#f08c00"
    assert manage.main(["set-color", "Mom", "notacolor"]) == 1
