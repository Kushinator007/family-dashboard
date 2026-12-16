-- STAGED (decision I1). Additive only. Production columns keep their names and meaning:
--   starts_at  = original start_local; ends_at = original end_local (NULL: all-day = that day,
--   timed = one hour, the rule the display already uses); notes = original description;
--   deleted_at = soft delete (the original's queries gain "deleted_at IS NULL").
-- Existing events join the local calendar (id 1, created in 009).
ALTER TABLE events ADD COLUMN calendar_id INTEGER REFERENCES calendars(id) ON DELETE CASCADE;
ALTER TABLE events ADD COLUMN category_id INTEGER REFERENCES event_categories(id) ON DELETE SET NULL;
ALTER TABLE events ADD COLUMN external_id TEXT;
ALTER TABLE events ADD COLUMN location TEXT NOT NULL DEFAULT '';
ALTER TABLE events ADD COLUMN tz TEXT;                       -- NULL = the device's zone (all existing rows)
ALTER TABLE events ADD COLUMN rrule TEXT;                    -- RFC 5545 RRULE, NULL = one-off
ALTER TABLE events ADD COLUMN exdates TEXT NOT NULL DEFAULT '[]';
ALTER TABLE events ADD COLUMN color TEXT;
ALTER TABLE events ADD COLUMN kind TEXT NOT NULL DEFAULT 'event';
ALTER TABLE events ADD COLUMN year_of_origin INTEGER;
ALTER TABLE events ADD COLUMN reminders TEXT NOT NULL DEFAULT '[]';
UPDATE events SET calendar_id = 1 WHERE calendar_id IS NULL;
CREATE INDEX IF NOT EXISTS events_calendar ON events (calendar_id, starts_at);
