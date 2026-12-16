-- show_from: when a reminder appears on the screen. NULL = always; N = from N days before its due date.
-- important: highlighted and listed first.
ALTER TABLE tasks ADD COLUMN show_from INTEGER;
ALTER TABLE tasks ADD COLUMN important INTEGER NOT NULL DEFAULT 0;
-- Keep today's behaviour: repeating reminders appear on their day, one-offs always.
UPDATE tasks SET show_from = 0 WHERE repeat != '';
