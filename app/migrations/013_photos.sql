-- STAGED (decision I1; used from milestone I-4). Additive only; files on disk are not touched.
-- Existing photos keep id, filename (the identity the original calls uuid: filename without ".jpg"),
-- width, height, uploaded_by, created_at and fit ('fit' | 'fill' as production defines them;
-- the original's 'crop' is production's 'fill', translated in code).
ALTER TABLE photos ADD COLUMN album_id INTEGER REFERENCES albums(id) ON DELETE SET NULL;
ALTER TABLE photos ADD COLUMN original_name TEXT NOT NULL DEFAULT '';
ALTER TABLE photos ADD COLUMN mime TEXT NOT NULL DEFAULT 'image/jpeg';
ALTER TABLE photos ADD COLUMN bytes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE photos ADD COLUMN sha256 TEXT;                   -- filled by the re-ingest step, NULL until then
ALTER TABLE photos ADD COLUMN derived_bytes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE photos ADD COLUMN taken_at TEXT;
ALTER TABLE photos ADD COLUMN caption TEXT NOT NULL DEFAULT '';
ALTER TABLE photos ADD COLUMN favorite INTEGER NOT NULL DEFAULT 0;
ALTER TABLE photos ADD COLUMN position INTEGER NOT NULL DEFAULT 0;
ALTER TABLE photos ADD COLUMN dominant TEXT NOT NULL DEFAULT '#202020';
ALTER TABLE photos ADD COLUMN missing INTEGER NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS photos_album ON photos(album_id, position);
CREATE INDEX IF NOT EXISTS photos_sha ON photos(sha256);
