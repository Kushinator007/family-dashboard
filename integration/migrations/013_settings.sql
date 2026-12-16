-- STAGED (decision I1). The original's settings (JSON values) and production's (plain text)
-- share the table: their key sets do not overlap, and each side only reads its own keys
-- (production: settings.DEFAULTS; original: services/settings.DEFAULTS). Existing rows unchanged.
ALTER TABLE settings ADD COLUMN updated_at TEXT;
