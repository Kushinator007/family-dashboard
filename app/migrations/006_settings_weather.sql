-- Household settings (night mode, weather place) and the last weather reading.
CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE weather_cache (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    fetched_at TEXT,
    data       TEXT,          -- JSON from Open-Meteo (trimmed)
    error      TEXT
);
