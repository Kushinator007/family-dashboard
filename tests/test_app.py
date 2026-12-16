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
