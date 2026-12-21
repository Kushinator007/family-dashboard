"""Installable phone app: manifest, icons, service worker, and what the service worker must never cache."""
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import BASE_DIR, app

LAN = {"X-Dashboard-Via": "lan"}


def phone():
    return TestClient(app, client=("127.0.0.1", 50000), headers=LAN, base_url="https://famdash.local")


def test_manifest_is_installable():
    r = phone().get("/manifest.webmanifest")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/manifest+json")
    m = r.json()
    assert m["display"] == "standalone" and m["start_url"] == "/screen" and m["scope"] == "/"
    sizes = {(i["sizes"], i.get("purpose", "any")) for i in m["icons"]}
    assert ("192x192", "any") in sizes and ("512x512", "any") in sizes and ("512x512", "maskable") in sizes
    for icon in m["icons"]:
        path = BASE_DIR / icon["src"].lstrip("/").replace("static/", "static/", 1)
        w, h = Image.open(path).size
        assert f"{w}x{h}" == icon["sizes"], icon["src"]


def test_apple_touch_icon_is_180():
    assert Image.open(BASE_DIR / "static" / "icons" / "icon-180.png").size == (180, 180)


def test_service_worker_served_at_root_with_version():
    r = phone().get("/sw.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert r.headers["cache-control"] == "no-cache"
    assert "__VERSION__" not in r.text and 'const VERSION = "' in r.text


def test_service_worker_never_caches_sensitive_paths():
    body = (BASE_DIR / "static" / "sw.js").read_text(encoding="utf-8")
    for pattern in (r"/^\/login/", r"/^\/logout/", r"/^\/admin/", r"/^\/display/", r"/^\/api\//"):
        assert pattern in body, pattern
    assert 'req.method !== "GET"' in body          # changes are never answered from a cache


def test_phone_pages_link_manifest_and_icon():
    page = phone().get("/login").text
    assert '<link rel="manifest" href="/manifest.webmanifest">' in page
    assert 'rel="apple-touch-icon" href="/static/icons/icon-180.png"' in page
    assert "/static/pwa.js" in page


def test_kiosk_page_does_not_load_the_phone_app():
    kiosk = TestClient(app, client=("127.0.0.1", 50001))
    page = kiosk.get("/display").text
    assert "manifest.webmanifest" not in page and "pwa.js" not in page


def test_manifest_and_worker_need_no_login_and_reveal_nothing():
    # Fetched before sign-in by the browser; must not carry household data.
    c = TestClient(app, client=("192.0.2.9", 50002), headers=LAN)
    for path in ("/manifest.webmanifest", "/sw.js", "/static/offline.html"):
        r = c.get(path)
        assert r.status_code == 200 and "set-cookie" not in r.headers, path
