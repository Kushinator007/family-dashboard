"""The dev tools live only in the dev wrapper (app.dev.server); the production app has none of them."""
import pytest
from fastapi.testclient import TestClient

from app.main import app as production

LOCAL = ("127.0.0.1", 50000)   # the kiosk browser on the Pi (and the dev browser on a workstation)

DEV_PAGES = ["/dev", "/dev/simulator", "/dev/phone", "/dev/gallery", "/dev/api/hardware", "/dev/static/dev.js",
             "/dev/studio", "/dev/directions", "/dev/proposals/display", "/dev/api/reference", "/dev/api/production"]


@pytest.fixture
def dev():
    from app.dev.server import create_dev_app
    with TestClient(create_dev_app(seed=False), client=LOCAL) as client:
        yield client


@pytest.fixture
def seeded(dev):
    from app.dev import demo
    demo.seed()
    return dev


def test_production_app_has_no_dev_routes():
    client = TestClient(production)
    for path in DEV_PAGES + ["/dev/login/Alex"]:
        assert client.get(path).status_code == 404, path


def test_production_imports_nothing_from_dev():
    import app.main
    source = open(app.main.__file__, encoding="utf-8").read()
    assert "app.dev" not in source and "dev_mode" not in source


def test_dev_routes_present_in_dev_server(dev):
    for path in DEV_PAGES:
        assert dev.get(path).status_code == 200, path


def test_dev_server_still_serves_production_routes(seeded):
    assert seeded.get("/healthz").json()["status"] == "ok"
    html = seeded.get("/display").text
    assert "Coming up" in html and "School concert" in html
    assert "/dev/" not in html and "SIMULATED" not in html


def test_framing_relaxed_only_in_dev(seeded):
    prod = TestClient(production, client=LOCAL).get("/display")
    assert prod.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in prod.headers["content-security-policy"]
    dev = seeded.get("/display")
    assert dev.headers["x-frame-options"] == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in dev.headers["content-security-policy"]
    assert "default-src 'self'" in dev.headers["content-security-policy"]   # the rest is untouched


def test_demo_seed_refuses_non_dev_database(monkeypatch, tmp_path):
    from app.dev import demo
    monkeypatch.setenv("DASHBOARD_DB", "/var/lib/family-dashboard/dashboard.db")
    with pytest.raises(demo.NotADevDatabase):
        demo.seed()
    monkeypatch.setattr(demo, "DEV_DATA", tmp_path / "devdata")
    monkeypatch.setattr(demo.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    monkeypatch.setenv("DASHBOARD_DB", str(tmp_path / "elsewhere" / "dashboard.db"))
    with pytest.raises(demo.NotADevDatabase):
        demo.apply_state("night-on")


def test_demo_login_opens_phone_pages(seeded):
    r = seeded.get("/dev/login/Sam?next=/calendar")
    assert r.status_code == 200 and "School concert" in r.text
    assert seeded.get("/dev/login/Sam?next=//evil.example").url.path == "/tasks"
    assert seeded.get("/dev/login/Nobody").status_code == 404


def test_admin_page_reviewable_in_dev_only(seeded):
    seeded.get("/dev/login/Admin?next=/tasks")
    r = seeded.get("/admin")
    assert r.status_code == 200 and "Admin" in r.text
    prod = TestClient(production, client=LOCAL, follow_redirects=False)
    prod.cookies = seeded.cookies
    assert prod.get("/admin").status_code == 303        # production still requires the Tailscale route


def test_review_states(seeded):
    from app import db, settings, tasks
    seeded.post("/dev/api/production/state/night-on")
    assert seeded.get("/display/config.json").json()["night_enabled"] is True
    seeded.post("/dev/api/production/state/night-off")
    assert seeded.get("/display/config.json").json()["night_enabled"] is False
    seeded.post("/dev/api/production/state/alert")
    assert "Take your medicine" in seeded.get("/display/alerts").text
    seeded.post("/dev/api/production/state/alerts-clear")
    assert "Take your medicine" not in seeded.get("/display/alerts").text
    seeded.post("/dev/api/production/state/empty")
    assert "Nothing to do" in seeded.get("/display/tasks").text
    assert seeded.post("/dev/api/production/state/format-disk").status_code == 404
    out = seeded.post("/dev/api/production/reset").json()
    assert out["photos"] == 5 and "Alex" in out["people"]
    assert len(seeded.get("/display/photos.json").json()["photos"]) == 5
    with db.get_conn() as conn:
        assert settings.get_all(conn)["night_enabled"] == "0"
        assert not tasks.alerts(conn)          # demo data never pops up on its own


def test_hardware_api_round_trip(dev):
    dev.post("/dev/api/hardware/reset")
    r = dev.patch("/dev/api/hardware", json={"wifi": {"connected": False}})
    assert r.status_code == 200 and r.json()["internet"] is False
    assert dev.patch("/dev/api/hardware", json={"bogus": 1}).status_code == 422
    assert dev.post("/dev/api/hardware/power/explode").status_code == 404
    r = dev.post("/dev/api/hardware/wifi/connect", json={"ssid": "SimulatedHome", "password": "x"})
    assert r.json() == {"ok": True, "source": "simulated"}
    dev.post("/dev/api/hardware/reset")


def test_reference_bridge_reports_not_running(dev, monkeypatch, tmp_path):
    from app.dev import reference
    monkeypatch.setattr(reference, "CREDS", tmp_path / "missing.json")
    monkeypatch.setattr(reference, "CREDS_FIXES", tmp_path / "missing-fixes.json")
    assert dev.get("/dev/api/reference").json() == {"running": False}
    assert dev.get("/dev/api/reference?target=fixes").json() == {"running": False}
    assert dev.get("/dev/api/reference?target=../etc").status_code == 404
    assert dev.post("/dev/api/reference/show/1").status_code == 503
    assert dev.post("/dev/api/reference/direction/zzz").status_code == 404
    assert dev.post("/dev/api/reference/mock/rm-rf").status_code == 404


def test_display_proposal_is_production_plus_one_stylesheet(seeded):
    prod = seeded.get("/display").text
    proposal = seeded.get("/dev/proposals/display").text
    assert '<script src="/static/clock.js">' in proposal and "Call the plumber" in proposal
    assert proposal.count("/dev/static/proposals/display-responsive.css") == 1
    # Home is now the family cards (docs/DESIGN.md); the proposal keeps showing the earlier dashboard layout.
    assert prod.startswith("<!doctype html>")
    assert seeded.get("/dev/proposals/clock", follow_redirects=False).status_code == 301


def test_review_scene_names_fit_the_originals_limit():
    from app.dev import reference
    names = [reference.REVIEW + n for n, _, _ in reference.REVIEW_SCENES]
    assert all(len(n) <= 60 for n in names)      # the original truncates nothing: SceneIn max_length=60
    assert len(set(names)) == len(names)


def test_reference_instances_keep_their_cookies_apart():
    """8000, 8100 and 8101 share the host 127.0.0.1, and browsers ignore ports for cookies."""
    import importlib.util
    from pathlib import Path
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    spec = importlib.util.spec_from_file_location(
        "reference_serve", Path(__file__).resolve().parents[1] / "scripts" / "reference_serve.py")
    rs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rs)

    async def login(request: Request):
        r = JSONResponse({"ok": True})
        r.set_cookie("ff_session", "tok-8101", httponly=True)
        return r

    async def whoami(request: Request):
        return JSONResponse(dict(request.cookies))

    inner = Starlette(routes=[Route("/login", login), Route("/whoami", whoami)])
    c = TestClient(rs.wrap(inner, 8101))
    assert c.get("/login").headers["set-cookie"].startswith("ff_session__8101=tok-8101")
    # What a browser sends to 127.0.0.1:8101: its own cookie plus the other instances'.
    seen = c.get("/whoami", headers={"cookie": "fd_session=prod; ff_session__8100=tok-8100; "
                                               "ff_session__8101=tok-8101; ff_display__8100=disp"}).json()
    assert seen == {"ff_session": "tok-8101"}
    assert c.get("/whoami", headers={"cookie": "fd_session=prod; ff_session=unsuffixed"}).json() == {}


def test_reference_network_simulation_changes_only_the_mock(monkeypatch):
    """Studio buttons Internet out/back, Tailscale off/on: in-memory mock only, loopback only."""
    import importlib.util
    import threading
    from pathlib import Path
    from types import SimpleNamespace
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    spec = importlib.util.spec_from_file_location(
        "reference_serve", Path(__file__).resolve().parents[1] / "scripts" / "reference_serve.py")
    rs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rs)

    class Mock:
        kind = "mock"
        caps = SimpleNamespace(tailscale=True)

        def __init__(self):
            self._lock = threading.Lock()
            self.status = SimpleNamespace(mode="client", internet=True)

        def tailscale_status(self):
            return {"installed": True, "running": True, "url": "https://frame.example.ts.net", "ips": ["100.1.2.3"]}

    published = []
    st = SimpleNamespace(hw=Mock(), bus=SimpleNamespace(publish=lambda *a: published.append(a)),
                         network=SimpleNamespace(refresh=lambda: None, public_status=lambda: {"mode": "client"}))

    async def status(request):
        return JSONResponse({"network": {"internet": st.hw.status.internet}})

    inner = Starlette(routes=[Route("/api/status", status)])
    inner.state.ff = st
    local = TestClient(rs.wrap(inner, 8101), client=("127.0.0.1", 5000))

    assert local.post("/dev/mock/internet-down").json()["ok"]
    body = local.get("/api/status").json()
    assert body["network"]["internet"] is False
    assert body["tailscale"] == {"installed": True, "running": True, "url": "https://frame.example.ts.net"}
    local.post("/dev/mock/tailscale-down")
    assert local.get("/api/status").json()["tailscale"]["running"] is False
    local.post("/dev/mock/tailscale-up")
    local.post("/dev/mock/internet-up")
    assert local.get("/api/status").json() == {"network": {"internet": True}, "tailscale": {
        "installed": True, "running": True, "url": "https://frame.example.ts.net"}}
    assert len(published) == 4 and all(p[0] == "network" for p in published)

    # never from another machine, never on real hardware
    remote = TestClient(rs.wrap(inner, 8101), client=("192.168.1.20", 5000))
    assert remote.post("/dev/mock/internet-down").status_code == 403
    st.hw.kind = "pi"
    assert local.post("/dev/mock/internet-down").status_code == 403
    assert st.hw.status.internet is True


def test_screenshot_endpoint_only_captures_local_pages(dev):
    for url in ("http://example.com/", "https://192.168.1.10/display", "//evil.example/x"):
        assert dev.post("/dev/api/screenshot", json={"url": url}).status_code == 400
    assert dev.post("/dev/api/screenshot", json={"url": "/display", "width": 50000}).status_code == 400
