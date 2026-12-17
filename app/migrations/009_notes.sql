-- Sticky notes for notes mode (noticeboard). Newest/pinned first. Soft delete keeps the audit trail simple.
-- Note: Zach's staged FamilyFrame migrations (integration/migrations/009-013) must be renumbered after this one.
CREATE TABLE notes (
    id          INTEGER PRIMARY KEY,
    body        TEXT NOT NULL,
    color       TEXT NOT NULL DEFAULT 'yellow',   -- yellow, green, blue, pink, white (see app/notes.py)
    pinned      INTEGER NOT NULL DEFAULT 0,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    deleted_at  TEXT
);
