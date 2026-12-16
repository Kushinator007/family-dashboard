-- STAGED (decisions I1, I6). Additive only: v0.10 keeps working on the migrated database.
-- users.name stays the login and display name; role 'family' is the original's 'member'
-- (mapped in code, so the CHECK constraint and every existing row stay as they are).
-- Password hashes are NOT rewritten: the unified verify accepts both formats (integration/passwords.py).
ALTER TABLE users ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0;

-- Sessions gain what the original's session list shows. Existing sessions stay valid (no re-login).
-- role NULL = take it from the user; the kiosk needs no session (it is identified by is_local()).
ALTER TABLE sessions ADD COLUMN role TEXT;
ALTER TABLE sessions ADD COLUMN label TEXT NOT NULL DEFAULT '';
ALTER TABLE sessions ADD COLUMN last_seen_at TEXT;
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
