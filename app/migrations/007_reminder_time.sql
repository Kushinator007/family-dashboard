-- Timed reminders: at due_date + due_time the screen shows a pop-up until it's ticked off or snoozed.
ALTER TABLE tasks ADD COLUMN due_time TEXT;          -- 'HH:MM' local time, optional
ALTER TABLE tasks ADD COLUMN snooze_until TEXT;      -- UTC ISO; pop-up hidden until then
