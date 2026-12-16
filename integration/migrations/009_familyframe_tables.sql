-- STAGED (decision I1, not approved): moves to app/migrations/ only after Anton approves.
-- New tables for the original FamilyFrame's features, copied from pi-display-ui 0700ccc
-- (backend/familyframe/migrations/0001_initial.sql) unchanged. Nothing existing is altered.
-- Times in *_at columns are UTC ISO strings written by the application.

CREATE TABLE pairing_codes (
    code_hash  TEXT PRIMARY KEY,
    role       TEXT NOT NULL CHECK (role IN ('admin', 'member')),
    created_by INTEGER REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used_at    TEXT
);

CREATE TABLE albums (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    position    INTEGER NOT NULL DEFAULT 0,
    cover_photo INTEGER,
    created_at  TEXT NOT NULL
);

CREATE TABLE calendars (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    color       TEXT NOT NULL DEFAULT '#c2410c',
    source      TEXT NOT NULL DEFAULT 'local',  -- local | ics
    source_ref  TEXT,                           -- for ics: the calendar_sync.source key, never the URL
    read_only   INTEGER NOT NULL DEFAULT 0,
    visible     INTEGER NOT NULL DEFAULT 1,
    sync_state  TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE event_categories (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    color TEXT NOT NULL,
    icon  TEXT NOT NULL DEFAULT ''
);

CREATE TABLE notes (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL DEFAULT 'note' CHECK (kind IN ('note', 'sticky', 'reminder')),
    title       TEXT NOT NULL DEFAULT '',
    body        TEXT NOT NULL DEFAULT '',
    color       TEXT NOT NULL DEFAULT 'yellow',
    pinned      INTEGER NOT NULL DEFAULT 0,
    on_display  INTEGER NOT NULL DEFAULT 1,
    due_at      TEXT,
    expires_at  TEXT,
    position    INTEGER NOT NULL DEFAULT 0,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE lists (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'todo' CHECK (kind IN ('todo', 'shopping', 'checklist')),
    color       TEXT NOT NULL DEFAULT 'sage',
    pinned      INTEGER NOT NULL DEFAULT 0,
    on_display  INTEGER NOT NULL DEFAULT 1,
    hide_done   INTEGER NOT NULL DEFAULT 0,
    position    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE list_items (
    id         INTEGER PRIMARY KEY,
    list_id    INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    due_at     TEXT,
    position   INTEGER NOT NULL DEFAULT 0,
    done_at    TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX list_items_list ON list_items(list_id, position);

CREATE TABLE messages (
    id          INTEGER PRIMARY KEY,
    text        TEXT NOT NULL,
    style       TEXT NOT NULL DEFAULT 'banner' CHECK (style IN ('banner', 'fullscreen')),
    from_name   TEXT NOT NULL DEFAULT '',
    expires_at  TEXT,
    dismissed   INTEGER NOT NULL DEFAULT 0,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE scenes (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    type       TEXT NOT NULL CHECK (type IN ('photo', 'clock', 'calendar', 'notes', 'dashboard', 'message', 'sleep')),
    config     TEXT NOT NULL DEFAULT '{}',
    builtin    INTEGER NOT NULL DEFAULT 0,
    position   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE schedules (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 1,
    days       INTEGER NOT NULL DEFAULT 127,
    start_time TEXT NOT NULL,
    end_time   TEXT NOT NULL,
    scenes     TEXT NOT NULL DEFAULT '[]',
    brightness INTEGER,
    night      INTEGER NOT NULL DEFAULT 0,
    position   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE overrides (
    id         INTEGER PRIMARY KEY,
    scene_id   INTEGER NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
    expires_at TEXT,
    created_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE system_log (
    id         INTEGER PRIMARY KEY,
    level      TEXT NOT NULL,
    source     TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Existing calendars become rows here, so the original's calendar code sees them.
-- id 1 = the household's local calendar (production `events`); one read-only row per Google feed.
INSERT INTO calendars (id, name, color, source, read_only, created_at)
VALUES (1, 'Family', '#e0a340', 'local', 0, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'));
INSERT INTO calendars (name, color, source, source_ref, read_only, created_at)
SELECT label, color, 'ics', source, 1, strftime('%Y-%m-%dT%H:%M:%SZ', 'now') FROM calendar_sync ORDER BY source;
