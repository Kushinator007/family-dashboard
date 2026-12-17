# Design decisions

Every layout, colour and organisation decision Anton makes in the design sessions. Future sessions follow this file;
change it only when Anton decides something new. Specs for each mode's content stay in `docs/MODES.md`.

## Theme (Anton, 2026-12-17)
- Black and white everywhere, with **red accents** (`#e53935`) for "!", overdue items, shared family events and
  "what's active now" marks.
- Person colours: Anton purple, Mom orange, Dad green, Zach blue (set per account with `app.manage set-color`).
- Important reminders: bold text with a red "!" in front; no colour change.

## Wall screen organisation (Anton, 2026-12-17)
- **Landing page = Home**: the usual dashboard (clock, weather, events, reminders over the background photo).
- A **dock** sits centred along the bottom of every screen: Home, Theater, Clock, Reminders, Notes, Messages,
  Calendar, Health. A tap switches the screen (once touch works); phones can do the same.
  - Look: one slim flat-black bar, thin border, line icons with a short label; the current screen is white with a
    small red underline. No blur or animation beyond a short fade (Pi 3 renders in software).
  - Visibility setting (`dock`): **Show, but hide in Theater** (default), Always show, or Hide. When hidden, a tap
    on the bottom edge brings it back for 10 seconds.
  - Every screen leaves room above the dock; the dashboard shows at most 3 events and 6 reminders with it.
- Full-screen modes: Theater (photo slideshow or a single photo), Clock, Reminders, Notes & lists (sticky notes),
  Messages, Calendar, Health. Each returns to Home after 30 minutes. Night dimming and reminder pop-ups show over
  all of them. The 6-card Family dashboard stays available from the phone ("Family cards"), not in the dock.
- Reminders mode: today's list large on the left (tick to finish), a "Later" column on the right.
- Messages mode: the newest message large with the sender's colour bar, earlier ones in a column (cleared ones faded).
- Times are always on one line ("4:31 AM").

## Phone organisation (Anton, 2026-12-17)
- The phone's landing page is **Screen** (`/screen`), standing for the dashboard: a card with what's on the wall now
  (and minutes until it goes back to Home) with **Back to Home**, a grid of the full-screen modes, and the dock setting.
- Each mode has its own page (`/screen/<mode>`) with **Start** / **Stop** and that mode's options. Options so far:
  Theater: photo interval and theater album; other modes link to where their content is edited. Anton decides which
  further in-mode controls each page gets.
