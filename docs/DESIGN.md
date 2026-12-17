# Design decisions

Every layout, colour and organisation decision Anton makes in the design sessions. Future sessions follow this file;
change it only when Anton decides something new. Specs for each mode's content stay in `docs/MODES.md`.

## Theme (Anton, 2026-12-17)
- Black and white everywhere, with **red accents** (`#e53935`) for "!", overdue items, shared family events and
  "what's active now" marks.
- Person colours: Anton purple, Mom orange, Dad green, Zach blue (set per account with `app.manage set-color`).
- Important reminders: bold text with a red "!" in front; no colour change.
- **Background colour** (Anton, 2026-12-17, round 5): Settings & admin → Look offers presets that all keep white text,
  the red accent and the person colours readable: **Black** (default), **Charcoal**, **Slate**, **Forest**,
  **Espresso**. Each preset sets the page background and a slightly lighter card colour on the wall screen and the
  phone. With Black, the phone still follows its own light/dark setting; any other preset makes the phone dark.
- **Minimal but clearly organised** (Anton, 2026-12-17): on both the phone and the wall screen, sections must be easy
  to tell apart.

## Wall screen organisation (Anton, 2026-12-17)
- **Landing page = Home**: family cards. Layout (Anton, 2026-12-17, round 5): top row **one wide clock card** (where
  the photo card and the clock used to be) | coming up; bottom row weather | notes (half) | health (half) | month.
  The Home screen has **no photo card**. The clock is **24-hour `00:00`** (`14:29`), no "HRS" label, drawn with geometric monoline digits in the style of
  the **Sud** typeface Anton picked (round 0, flat-topped 3 and 5, straight 7; `modes/widgets/_home_digits.html`). Sud is a
  paid V&J Foundry font, so it is not shipped;
  the time is **3x** and the date **2x** their earlier size (92px to 276px,
  26px to 52px). The Notes card lists only the titles of active sticky notes and lists. The Health card is a simple
  heart with a red heartbeat line until WHOOP is connected. Cards are chosen in Settings & admin → Home screen
  (6 slots). This replaced the earlier clock-and-reminders dashboard (2026-12-17).
- **Home, round 6 (Anton, 2026-12-17; replaces the round 5 layout above):** top half = the clock card over the left
  2/3 (24-hour `00:00` in the Home digits with a small date under it) and the calendar ("Coming up") card over the
  right 1/3; bottom half = five equal tiles, left to right: **weather, notes, reminders, health, photos** (photos is a
  minimal camera drawing, no label). **Every tile is a button** that opens its screen (clock → Clock, calendar → Calendar,
  notes → Notes, reminders → Reminders, health → Health, photos → Theater; weather has no screen yet).
  **Home has no dock**; every other screen keeps it, so a Home tap is always one tap away. Saved older Home layouts
  reset to this one (7 slots).
- **Clock screen, round 6 (Anton, 2026-12-17):** three views switched by a Time / Analog / World pill at the top; the
  screen remembers the last one. **Time** = big 24-hour `00:00` and the date (what the Health placeholder showed).
  **Analog** = the large analog clock alone. **World** = Milan, Pittsburgh, St Petersburg, **Ericeira (Portugal)**,
  **Okinawa (Japan)** and the Timer / Stopwatch panel, in a 3x2 grid.
- A **dock** sits centred along the bottom of every screen: Home, Theater, Clock, Reminders, Notes, Messages,
  Calendar, Health. A tap switches the screen (once touch works); phones can do the same.
  - Look: one slim flat-black bar, thin border, line icons with a short label; the current screen is white with a
    small red underline. No blur or animation beyond a short fade (Pi 3 renders in software).
  - Visibility setting (`dock`): **Show, but hide in Theater** (default), Always show, or Hide. When hidden, a tap
    on the bottom edge brings it back for 10 seconds.
  - Every screen leaves room above the dock; the dashboard shows at most 3 events and 6 reminders with it.
- Full-screen modes: Theater (photo slideshow or a single photo), Clock, Reminders, Notes & lists (sticky notes),
  Messages, Calendar, Health. Each returns to Home after 30 minutes. Night dimming and reminder pop-ups show over
  all of them.
- Reminders mode: today's list large on the left (tick to finish), a "Later" column on the right.
- Messages mode: the newest message large with the sender's colour bar, earlier ones in a column (cleared ones faded).
- Times are always on one line ("4:31 AM").
- Clock mode (Anton, 2026-12-17, after a world-clock reference): left half a big analog clock with digital time and
  date; right half three city cards (**Milan, Pittsburgh, St Petersburg (Russia)**: city top left, UTC offset top
  right, big time, Day/Night) and a white **Timer / Stopwatch** panel (timer presets 1, 3, 5, 10, 15, 30 min, 1 h;
  stopwatch with pause/reset; red when a timer ends). Phones can run the same timer and stopwatch from the Clock page.
- Calendar mode (Anton, 2026-12-17, after a tablet calendar reference): left half the month with a **big month title
  and small dates**, today outlined in red, up to three dots per day in the person's colour; right half a card with
  today's weekday, month and a big date number, then today's and upcoming events grouped by day.

- The wall screen's Notes mode is titled **Notes** (not "Noticeboard").

## Phone organisation (Anton, 2026-12-17)
- Generous spacing: every section starts with a thin rule and clear space above it; tiles, buttons and forms have room
  between them.
- Sections (Anton, 2026-12-17, round 5): **bold section titles** with a short red mark above them, a separating line,
  bigger gaps between sections, bold field labels, and each form sitting on a softly highlighted panel. Still minimal:
  no icons or colours added beyond that.
- **No tab bar.** The phone's landing page (`/screen`) is a card with what's on the wall now (minutes until it goes
  back to Home, **Back to Home**) and then only tiles: Theater, Clock, Reminders, Notes, Messages, Calendar, Health,
  and **Settings & admin**. Every other page has a "‹ back" link to the tile it came from.
- **Settings & admin** holds Home screen management (the six cards, the dock setting), the background colour, schedules, night mode and the
  admin page link (admins over Tailscale). Photo and weather settings live on their own tile pages (Anton, 2026-12-17).
- Tiles: Theater, Clock, Reminders, Notes, Messages, Calendar, Weather, Health, Settings & admin.
- The status card says "Showing on the wall screen" / "Not on the wall screen" and the clock time when the wall goes
  back to Home by itself, instead of a countdown.
- **Theater page** (the Home photo picker was removed in round 5, since Home has no photo card): choose **One photo** or
  **Slideshow** for Theater; tap photos to pick the static photo or the slideshow photos (up to 5); slide change every
  **30 sec, 1 min or 5 min**; upload photos straight into the slideshow. "Manage all photos" keeps fit and delete.
- **Notes page**: make a sticky note and a new list right there; links to edit all notes and all lists.
  Messages has its own page (`/messages`).
- **Weather page**: current weather, town and °F/°C.
- Each mode has its own page (`/screen/<mode>`) with **Start** / **Stop** and that mode's options. Options so far:
  Theater: photo interval and theater album; Clock: timer and stopwatch; other modes link to where their content is
  edited. Anton decides which
  further in-mode controls each page gets.
