import json
from datetime import time

from app import db, settings, weather
from tests.test_app import csrf, kiosk_client, login, phone_client

FORECAST = {"current": {"temperature_2m": 40.6, "weather_code": 3},
            "daily": {"temperature_2m_max": [45.2], "temperature_2m_min": [31.9],
                      "precipitation_probability_max": [60]}}
GEO = {"results": [{"name": "Brooklyn", "admin1": "New York", "country": "United States",
                    "latitude": 40.6501, "longitude": -73.94958}]}


def fake_get(url):
    if "geocoding" in url:
        return {} if "Nowhere" in url else GEO
    return FORECAST


def test_is_night_crosses_midnight():
    s = dict(settings.DEFAULTS)
    assert settings.is_night(s, time(23, 0)) and settings.is_night(s, time(3, 0))
    assert not settings.is_night(s, time(6, 30)) and not settings.is_night(s, time(12, 0))
    s["night_enabled"] = "0"
    assert not settings.is_night(s, time(23, 0))


def test_valid_hhmm():
    assert settings.valid_hhmm("07:05") == "07:05"
    assert settings.valid_hhmm("24:00") is None and settings.valid_hhmm("7pm") is None


def test_settings_save_geocodes_and_fetches(users, monkeypatch):
    monkeypatch.setattr(weather, "_get_json", fake_get)
    with phone_client() as c:
        login(c)
        token = csrf(c)
        r = c.post("/settings", data={"csrf_token": token, "night_enabled": "1", "night_start": "21:30",
                                      "night_end": "07:00", "place": "Brooklyn", "units": "F"},
                   follow_redirects=False)
        assert "saved=1" in r.headers["location"]
        page = c.get("/weather").text   # weather moved to its own tile page (docs/DESIGN.md)
        assert "Brooklyn, New York, United States" in page and "41°F" in page and "Cloudy" in page
    with kiosk_client() as k:
        cfg = k.get("/display/config.json").json()
        assert cfg["night_enabled"] and cfg["night_start"] == "21:30" and cfg["night_end"] == "07:00"
        assert cfg["photo_minutes"] == 5 and cfg["night_dim"] == 82
        html = k.get("/display/weather").text
        assert "41°" in html and "H 45°" in html and "60% rain" in html
        assert "41°" in k.get("/display/weather").text   # Home shows weather only if a card is set to it


def test_unknown_town_and_bad_hours(users, monkeypatch):
    monkeypatch.setattr(weather, "_get_json", fake_get)
    with phone_client() as c:
        login(c)
        r = c.post("/settings", data={"csrf_token": csrf(c), "night_start": "late", "night_end": "07:00",
                                      "place": "Nowhere"}, follow_redirects=False)
        assert "saved=0" in r.headers["location"]
        page = c.get(r.headers["location"]).text
        assert "Night hours must look like" in page or "find a town" in page
    with db.get_conn() as conn:
        s = settings.get_all(conn)
    assert s["night_start"] == "22:00" and s["weather_place"] == "" and s["night_enabled"] == "0"


def test_fetch_failure_keeps_last_reading(users, monkeypatch):
    monkeypatch.setattr(weather, "_get_json", fake_get)
    with db.get_conn() as conn:
        settings.put(conn, weather_lat="40.65", weather_lon="-73.95")
        assert weather.refresh(conn) == "ok"

    def boom(url):
        raise OSError("network down")
    monkeypatch.setattr(weather, "_get_json", boom)
    with db.get_conn() as conn:
        assert weather.refresh(conn).startswith("FAILED")
        assert weather.current(conn)["temp"] == 41


def test_old_reading_is_hidden(users):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO weather_cache (id, fetched_at, data) VALUES (1, '2000-01-01T00:00:00Z', ?)",
                     (json.dumps({"temp": 1, "code": 0, "high": 2, "low": 0, "rain": 0}),))
        assert weather.current(conn) is None


def test_no_place_no_weather(users):
    with kiosk_client() as k:
        assert k.get("/display/weather").text.strip() == ""
    with db.get_conn() as conn:
        assert weather.refresh(conn).startswith("no place")


def test_kiosk_endpoints_refuse_lan(users):
    with phone_client() as c:
        login(c)
        assert c.get("/display/config.json", follow_redirects=False).status_code == 303
        assert c.get("/display/weather", follow_redirects=False).status_code == 303


def test_photo_interval_and_night_dim(users):
    with phone_client() as c:
        login(c)
        c.post("/settings", data={"csrf_token": csrf(c), "night_start": "22:00", "night_end": "06:30",
                                  "photo_minutes": "0.5", "night_dim": "95"})
    with kiosk_client() as k:
        cfg = k.get("/display/config.json").json()
    assert cfg["photo_minutes"] == 0.5 and cfg["night_dim"] == 95
    with phone_client() as c:
        login(c)
        c.post("/settings", data={"csrf_token": csrf(c), "night_start": "22:00", "night_end": "06:30",
                                  "photo_minutes": "7", "night_dim": "100"})
    with kiosk_client() as k:
        cfg = k.get("/display/config.json").json()
    assert cfg["photo_minutes"] == 5 and cfg["night_dim"] == 82   # bad values fall back to defaults
