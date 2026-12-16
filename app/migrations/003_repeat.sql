-- Recurring reminders. repeat: '' (none), 'daily', 'weekdays', 'weekly', 'monthly'.
-- Ticking off a repeating reminder creates the next one; next_id links to it so "undo" can remove it.
ALTER TABLE tasks ADD COLUMN repeat TEXT NOT NULL DEFAULT '';
ALTER TABLE tasks ADD COLUMN next_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL;
