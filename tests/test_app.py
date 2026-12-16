from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_display_renders_clock():
    r = client.get("/display")
    assert r.status_code == 200
    assert 'id="clock"' in r.text


def test_root_redirects_to_display():
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/display"


def test_display_ping_updates_health():
    r = client.post("/api/v1/display/ping")
    assert r.status_code == 204
    h = client.get("/healthz").json()
    assert h["seconds_since_display_ping"] is not None
    assert h["seconds_since_display_ping"] <= 1
