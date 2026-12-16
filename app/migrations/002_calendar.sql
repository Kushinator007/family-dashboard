-- Local calendar events. Times are naive local time of the device ('YYYY-MM-DDTHH:MM');
-- all-day events store just 'YYYY-MM-DD' in starts_at.
CREATE TABLE events (
    id            INTEGER PRIMARY KEY,
    title         TEXT NOT NULL,
    notes         TEXT NOT NULL DEFAULT '',
    starts_at     TEXT NOT NULL,
    ends_at       TEXT,
    all_day       INTEGER NOT NULL DEFAULT 0,
    owner_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,  -- NULL = everyone
    created_by    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    deleted_at    TEXT
);
CREATE INDEX events_start ON events (deleted_at, starts_at);

-- Read-only copy of external (Google iCal) calendars, replaced on every sync.
CREATE TABLE calendar_cache (
    source     TEXT NOT NULL,       -- source key, e.g. 'GOOGLE_ICAL_URL_1'
    uid        TEXT NOT NULL,
    title      TEXT NOT NULL,
    starts_at  TEXT NOT NULL,       -- same local format as events
    ends_at    TEXT,
    all_day    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX calendar_cache_start ON calendar_cache (starts_at);

CREATE TABLE calendar_sync (
    source      TEXT PRIMARY KEY,
    label       TEXT NOT NULL,
    color       TEXT NOT NULL,
    last_ok_at  TEXT,
    last_error  TEXT
);
