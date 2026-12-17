import re

import pytest
from fastapi.testclient import TestClient

from app.main import app


def kiosk_client():
    return TestClient(app, client=("127.0.0.1", 50000))


def phone_client():
    return TestClient(app, client=("192.168.1.50", 50000))


def login(c, name="Mom", password="secret123"):
    return c.post("/login", data={"name": name, "password": password}, follow_redirects=False)


def csrf(c):
    page = c.get("/tasks").text
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)


# ---------- health and kiosk ----------

def test_healthz():
    with kiosk_client() as c:
        r = c.get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_display_renders_clock_for_kiosk():
    with kiosk_client() as c:
        r = c.get("/display")
    assert r.status_code == 200 and 'id="clock"' in r.text


def test_display_ping_updates_health():
    with kiosk_client() as c:
        assert c.post("/api/v1/display/ping").status_code == 204
        assert c.get("/healthz").json()["seconds_since_display_ping"] <= 1


def test_kiosk_routes_refuse_lan_clients(users):
    with phone_client() as c:
        assert c.get("/display", follow_redirects=False).status_code == 303
        assert c.post("/display/tasks/1/toggle", follow_redirects=False).status_code == 303


def test_kiosk_routes_refuse_proxied_requests():
    # Requests forwarded by Caddy arrive from 127.0.0.1 but carry the LAN header.
    with kiosk_client() as c:
        r = c.get("/display", headers={"X-Dashboard-Via": "lan"}, follow_redirects=False)
    assert r.status_code == 303


def test_root_redirects_by_audience():
    with kiosk_client() as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/display"
    with phone_client() as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/tasks"


# ---------- login ----------

def test_tasks_require_login(users):
    with phone_client() as c:
        r = c.get("/tasks", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_login_wrong_password(users):
    with phone_client() as c:
        assert login(c, password="nope").status_code == 401


def test_login_throttled_after_five_failures(users):
    with phone_client() as c:
        for _ in range(5):
            login(c, password="nope")
        assert login(c).status_code == 429


def test_login_sets_httponly_cookie(users):
    with phone_client() as c:
        r = login(c)
    assert r.status_code == 303
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_cookie_secure_behind_caddy(users):
    with kiosk_client() as c:
        r = c.post("/login", data={"name": "Mom", "password": "secret123"},
                   headers={"X-Dashboard-Via": "lan"}, follow_redirects=False)
    assert "secure" in r.headers["set-cookie"].lower()


# ---------- reminders ----------

def test_add_toggle_edit_delete(users):
    with phone_client() as c:
        login(c)
        token = csrf(c)
        c.post("/tasks", data={"title": "Take vitamins", "csrf_token": token})
        assert "Take vitamins" in c.get("/tasks").text

        with kiosk_client() as k:
            assert "Take vitamins" in k.get("/display/tasks").text

        c.post("/tasks/1/toggle", data={"csrf_token": token})
        assert 'class="check checked"' in c.get("/tasks").text  # ticked in the main list today

        c.post("/tasks/1", data={"title": "Take vitamins D", "csrf_token": token, "due_date": "2030-01-02"})
        assert "Take vitamins D" in c.get("/tasks").text

        c.post("/tasks/1/delete", data={"csrf_token": token})
        assert "Take vitamins" not in c.get("/tasks").text


def test_post_without_csrf_is_rejected(users):
    with phone_client() as c:
        login(c)
        r = c.post("/tasks", data={"title": "Sneaky", "csrf_token": "wrong"}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"
        assert "Sneaky" not in c.get("/tasks").text


def test_kiosk_can_tick_off(users):
    with phone_client() as c:
        login(c)
        c.post("/tasks", data={"title": "Water plants", "csrf_token": csrf(c)})
    with kiosk_client() as k:
        r = k.post("/display/tasks/1/toggle")
    assert r.status_code == 200 and 'class="done"' in r.text


def test_titles_are_escaped(users):
    with phone_client() as c:
        login(c)
        c.post("/tasks", data={"title": "<script>x</script>", "csrf_token": csrf(c)})
        assert "<script>x</script>" not in c.get("/tasks").text


def test_security_headers():
    with kiosk_client() as c:
        r = c.get("/healthz")
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]


def test_kiosk_shows_more_cue_past_eight(users):
    from app import db, tasks as t
    with db.get_conn() as conn:
        for i in range(10):
            t.create(conn, f"Item {i}", None, None, None, None)
    with kiosk_client() as k:
        assert "+2 more on the phone" in k.get("/display/tasks").text
