"""The dev tools exist only when explicitly enabled."""
from fastapi.testclient import TestClient

from app.main import create_app

DEV_PAGES = ["/dev", "/dev/simulator", "/dev/phone", "/dev/gallery", "/dev/api/hardware", "/dev/static/dev.js",
             "/dev/studio", "/dev/directions", "/dev/proposals/clock", "/dev/api/reference"]


def test_dev_routes_absent_in_production(monkeypatch):
    monkeypatch.delenv("FAMILY_DASHBOARD_DEV", raising=False)
    client = TestClient(create_app())
    for path in DEV_PAGES:
        assert client.get(path).status_code == 404, path


def test_dev_routes_present_when_enabled(monkeypatch):
    monkeypatch.setenv("FAMILY_DASHBOARD_DEV", "1")
    client = TestClient(create_app())
    for path in DEV_PAGES:
        assert client.get(path).status_code == 200, path


def test_display_has_no_dev_controls_even_in_dev_mode():
    client = TestClient(create_app(dev=True))
    html = client.get("/display").text
    assert "/dev/" not in html
    assert "SIMULATED" not in html


def test_hardware_api_round_trip():
    client = TestClient(create_app(dev=True))
    client.post("/dev/api/hardware/reset")
    r = client.patch("/dev/api/hardware", json={"wifi": {"connected": False}})
    assert r.status_code == 200 and r.json()["internet"] is False
    assert client.patch("/dev/api/hardware", json={"bogus": 1}).status_code == 422
    assert client.post("/dev/api/hardware/power/explode").status_code == 404
    r = client.post("/dev/api/hardware/wifi/connect", json={"ssid": "SimulatedHome", "password": "x"})
    assert r.json() == {"ok": True, "source": "simulated"}
    client.post("/dev/api/hardware/reset")


def test_reference_bridge_reports_not_running(monkeypatch, tmp_path):
    from app.dev import reference
    monkeypatch.setattr(reference, "CREDS", tmp_path / "missing.json")
    client = TestClient(create_app(dev=True))
    assert client.get("/dev/api/reference").json() == {"running": False}
    assert client.post("/dev/api/reference/show/1").status_code == 503
    assert client.post("/dev/api/reference/direction/zzz").status_code == 404
    assert client.post("/dev/api/reference/mock/rm-rf").status_code == 404


def test_clock_proposal_reuses_production_clock_script():
    html = TestClient(create_app(dev=True)).get("/dev/proposals/clock").text
    assert '<script src="/static/clock.js">' in html
    assert 'id="clock"' in html and "proposal" in html
