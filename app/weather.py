"""Weather from Open-Meteo (free, no account or API key). https://open-meteo.com

`python -m app.weather` is run by family-dashboard-weather.timer every 30 minutes and stores the
reading in weather_cache. On failure the previous reading is kept, so the screen never goes blank.
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from app import db, settings

FORECAST = "https://api.open-meteo.com/v1/forecast"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
TIMEOUT = 10
STALE_AFTER_HOURS = 6

# WMO weather codes -> short words (no emoji fonts needed on the Pi).
CODES = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
    51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow", 80: "Showers", 81: "Showers",
    82: "Heavy showers", 85: "Snow showers", 86: "Snow showers", 95: "Thunderstorm",
    96: "Thunderstorm", 99: "Thunderstorm",
}


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "family-dashboard/1"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read(1_000_000))


def geocode(name: str) -> dict | None:
    """Town name -> {place, lat, lon}, or None if nothing matches."""
    q = urllib.parse.urlencode({"name": name.strip()[:100], "count": 1, "language": "en", "format": "json"})
    results = _get_json(f"{GEOCODE}?{q}").get("results") or []
    if not results:
        return None
    r = results[0]
    place = ", ".join(p for p in (r.get("name"), r.get("admin1"), r.get("country")) if p)
    return {"place": place, "lat": f"{r['latitude']:.4f}", "lon": f"{r['longitude']:.4f}"}


def fetch(lat: str, lon: str, units: str) -> dict:
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 1,
        "current": "temperature_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "temperature_unit": "fahrenheit" if units == "F" else "celsius",
    })
    raw = _get_json(f"{FORECAST}?{q}")
    return {
        "temp": round(raw["current"]["temperature_2m"]),
        "code": raw["current"]["weather_code"],
        "high": round(raw["daily"]["temperature_2m_max"][0]),
        "low": round(raw["daily"]["temperature_2m_min"][0]),
        "rain": raw["daily"].get("precipitation_probability_max", [None])[0],
    }


def store(conn, data: dict | None, error: str | None) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if data is not None:
        conn.execute("INSERT INTO weather_cache (id, fetched_at, data, error) VALUES (1, ?, ?, NULL) "
                     "ON CONFLICT(id) DO UPDATE SET fetched_at = excluded.fetched_at, data = excluded.data, "
                     "error = NULL", (now, json.dumps(data)))
    else:
        conn.execute("INSERT INTO weather_cache (id, error) VALUES (1, ?) "
                     "ON CONFLICT(id) DO UPDATE SET error = excluded.error", (error,))


def clear(conn) -> None:
    conn.execute("DELETE FROM weather_cache")


def current(conn) -> dict | None:
    """What the screen shows, or None (no place set, never fetched, or older than 6 hours)."""
    row = conn.execute("SELECT fetched_at, data FROM weather_cache WHERE id = 1").fetchone()
    if row is None or not row["data"]:
        return None
    age = datetime.now(timezone.utc) - datetime.fromisoformat(row["fetched_at"].replace("Z", "+00:00"))
    if age.total_seconds() > STALE_AFTER_HOURS * 3600:
        return None
    d = json.loads(row["data"])
    d["text"] = CODES.get(d.get("code"), "")
    return d


def refresh(conn) -> str:
    s = settings.get_all(conn)
    if not (s["weather_lat"] and s["weather_lon"]):
        return "no place set; nothing to fetch"
    try:
        store(conn, fetch(s["weather_lat"], s["weather_lon"], s["units"]), None)
        return "ok"
    except Exception as exc:  # network down, API change: keep the last reading
        store(conn, None, f"{type(exc).__name__}: {exc}"[:300])
        return f"FAILED: {type(exc).__name__}"


def main() -> int:
    db.migrate()
    with db.get_conn() as conn:
        result = refresh(conn)
    print(f"weather: {result}")
    return 1 if result.startswith("FAILED") else 0


if __name__ == "__main__":
    sys.exit(main())
