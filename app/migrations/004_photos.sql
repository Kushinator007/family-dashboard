-- Wallpaper photos. Files live in <data dir>/photos (screen size) and <data dir>/thumbs.
CREATE TABLE photos (
    id          INTEGER PRIMARY KEY,
    filename    TEXT NOT NULL UNIQUE,        -- random name, e.g. 3f9c...e1.jpg
    width       INTEGER NOT NULL,
    height      INTEGER NOT NULL,
    uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
