# Full-screen modes

> **v0.13 (2026-12-17):** Clock, Calendar, Photos (theater) and Notes are built in this app, designed after Zach's
> FamilyFrame screenshots (`familyframe-dev:docs/screenshots/directions/`) in Anton's black/white/red theme. The Svelte
> source (`pi-display-ui`) wasn't available, so Anton chose to build them here now; FamilyFrame's screens can replace
> them later under I2/I3. Health is still a placeholder. Any phone switches modes from Settings → Screen.

> **Dock and phone pages (2026-12-17):** a dock along the bottom of the screen switches modes with a tap, and each
> mode has a phone page with Start/Stop at `/screen/<mode>`. New modes: Reminders and Messages. Layout rules: `docs/DESIGN.md`.

The wall screen shows one **mode** at a time. **Dashboard** is the usual screen (clock, weather, events, reminders).
Admins (Anton, Zach) switch modes on the admin page (`/admin` → *Screen mode*, over Tailscale). The screen follows within ~10 s.

## How a mode is built (framework, v0.11)
- Registry: `app/modes.py` (`MODES`: key, label, hint, `ready`). A mode with `ready: False` shows `modes/placeholder.html`.
- Template: `app/templates/modes/<key>.html`, extending `modes/_base.html`. The base adds night dimming, timed-reminder
  pop-ups, the tap-for-details card, the heartbeat (`clock.js`) and mode switching (`mode.js`). Don't remove those.
- Styles: `app/static/modes.css` (shared) or `app/static/mode-<key>.css`. Screen is 1024x600, viewed across a room.
- Data for the page: add to the `display()` route in `app/main.py` (only for that mode), or a kiosk-only partial
  route under `/display/<key>/...` guarded by `require_local()`. Phone pages for a mode go under the family nav
  or admin page as the spec says.
- Memory: Pi 3B+ with 1 GB, Chromium in software rendering. Avoid big animations, blur, or video.
- Tests: `tests/test_modes.py` renders every mode; add a test file per mode.
- To finish a mode: build it, set `ready: True`, add tests, update `docs/ROADMAP.md`, and open a PR.

## Defaults decided (2026-12-17)
- Any household phone may switch modes (Anton, 2026-12-17, with A1). Until the FamilyFrame phone app lands, switching lives on the admin page.
- Anton (2026-12-17): a full-screen mode returns to the dashboard after **30 minutes** (`modes.RETURN_AFTER`, v0.12).
- Night dimming and reminder pop-ups appear over every mode (Anton confirmed).
- Theme everywhere: black and white with red accents ("!", overdue, shared family events). Person colors:
  set per account with `app.manage set-color` (Anton purple, Mom orange, Dad green, Zach blue).
- Switching: the phone's Screen pages, or the dock on the screen itself (`POST /display/mode`, kiosk only via `require_local`).

## Photo mode (`photo`)
Anton: full-screen slideshow or a single constant photo, taking over the whole screen.
- Albums: two lists, each up to **5 photos**, picked from the uploaded photos on the phone's Photos tab:
  - *Background album*: used as the dashboard wallpaper (today: all photos rotate).
  - *Theater album*: used by photo mode (full screen).
  - Anton confirmed: exactly these two albums. The background album may hold a single static photo.
- One photo in an album = constant photo; more = slideshow using the Settings interval (30 s to daily).
- Per-photo fit/fill setting is reused. Small clock in a corner is optional (ask).

## Clock mode (`clock`)
Anton: analog and digital clock across the whole screen.
- Large analog face (SVG, hands updated each second, no heavy animation) plus large digital time and the date.
- Open: weather line yes/no; 12-hour digital (default, US).

## Calendar mode (`calendar`)
Anton: current month, screen-wide: large month title, a grid of the dates as numbers; a date changes color if
something is scheduled that day; a small side list of upcoming calendar items that drive those colors.
- Sources: local events + Google calendars (`calendar_cache`). **No reminders** (Anton, 2026-12-17).
- Dates use the person's color; shared family events are red. Side list = upcoming calendar events only.

## Notes mode (`notes`)
Anton: full-screen digital sticky notes, easy to change, stack and remove ("notes stack").
- New `notes` table (text, color, created_by, position/order, deleted_at). Phone page to add, edit, reorder, remove.
- Defaults to confirm: text only; 5 sticky colors; up to 12 on screen (newest on top of the stack);
  removing from the phone (tap-to-remove on the screen once touch works).

## Health mode (`health`)
Anton: whole-screen health view, started from the app; for now placeholder spots for **weekly step average**,
**average heart rate**, and **daily/weekly strain**, to be filled later from WHOOP (via "NOOP").
- Also "gets a small portion of the current main screen": a compact health tile on the dashboard (later).
- Placeholder tiles with "—" values and a "connect later" note; a `health_metrics` table shaped for per-person
  daily values (person, date, metric, value), never in Git. Open: whose data (default: per person tiles).
- Privacy: health data only shown with that person's consent (docs/SECURITY.md).
