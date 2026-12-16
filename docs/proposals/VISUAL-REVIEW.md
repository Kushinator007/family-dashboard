# Visual review (2026-12-16)

Screenshots: `docs/screenshots/directions/` (curated) and `/dev/directions` (the full local set:
`python scripts/reference_shots.py`). Workstation fonts and rendering; recheck on the Pi panel before final choices.

## Directions

| Direction | Settings used | Impression | Best for |
|---|---|---|---|
| **A · Warm household** | cream theme, Fraunces serif, terracotta accent | The most finished: calm, warm, like a paper calendar on a kitchen wall. Serif clock reads well across the room | Dashboards, noticeboard, parents' everyday use |
| **B · Modern minimalist** | light or dark theme, Figtree sans, ocean accent | Clean and contemporary, but in this implementation it's A with different colours and font: same layouts, same cards | A second theme, not a separate design |
| **C · Photography-first** | dark theme, photo fill "crop", clock overlay | Photos are the hero; very little chrome | Idle hours and evenings; pairs with A for daytime dashboards |

Suggested decision for Zach and Anton: **A as the default, C as the photo/idle mode, B kept as the "modern" theme
switch.** The original's design system supports exactly that (themes are colour tokens only).

## Findings in the reference screens (fix when porting)

| # | Where | Size | Issue | Suggested fix |
|---|---|---|---|---|
| 1 | Noticeboard: checklist cards | 1024×600 | The third item is cut in half (`Coffee beans`, `Book car service`) with no cue that the card scrolls | Fit whole rows only, plus a "+2 more" line |
| 2 | Household dashboard | 600×1024 portrait | Agenda clips its last event; sticky notes cut mid-sentence; clock card mostly empty with a tiny "AM" | Portrait-specific slot sizes; clamp note text with an ellipsis |
| 3 | Month calendar | 1024×600 | Event labels are ~11 px: unreadable across a room | Larger chips with fewer per day ("+1"), or show dots and use agenda for detail |
| 4 | Photo with clock (C) | 1024×600 | Clock overlay ~55 px, much smaller than today's 180 px clock | Larger overlay option for across-the-room reading |
| 5 | Photo fullscreen | 800×480 | White clock over a light sky has weak contrast | Soft scrim under the overlay, or pick the corner by photo brightness |
| 6 | Direction B | all | Little visual difference from A | Accept as a theme, or design B separately later |
| 7 | Phone home | 390×844 | "Show on the frame" row scrolls sideways; the 4th card is cut at the edge | Intentional carousel: OK, but add an edge fade so it reads as scrollable |

Strengths worth keeping: the night clock (dim, warm, legible), the analog clock, the 1080p month view, the phone's
Frame page (64 px targets, plain words: "Back to usual", "Show now"), and photo screens with captions.

## Proposed fixes (V1-V8)

These are targeted fixes, not a redesign:

- **Patch:** [patches/familyframe-product.patch](patches/familyframe-product.patch), against `0700ccc`. It
  changes 12 Svelte files: CSS plus one class toggle for V1-V6; V7 adds markup for the network states. The same patch
  now also carries the product additions listed under "Product additions" below.
  The Tailscale state comes from `/api/status`, which the dev wrapper previews (the integrated backend adds it).
- **Where it is applied:** only in the git-ignored copy `.reference/familyframe-fixes`. The original repository is
  untouched.
- **How to review:** `python scripts/reference.py prepare-fixes`, then in the studio choose **Compare original /
  fixes**. Both copies show the same scene, layout and appearance side by side; **Screenshot** saves both.
- **Checks:** `svelte-check` reports 0 errors.

Before/after screenshots are in `docs/screenshots/visual-fixes/`. They were taken at 1024×600 unless noted, with
demo data and workstation fonts.

| # | Issue (finding) | Fix | Before → after |
|---|---|---|---|
| V1 | Checklist rows cut in half (1) | Checklist cards show whole rows only (wrapping flex column); the header count ("5 left") tells how many | Half rows: noticeboard 2, split 1 → 0 |
| V2 | Portrait dashboard clipping (2) | Agenda wraps by day; sticky notes clamp to 4 (or 2) lines with an ellipsis; compact clock scales with its card | Half rows 1 → 0; compact clock 32 → 49 px. The clock card still has spare space |
| V3 | Small month text (3) | Event chips at least 14 px; fewer per day on short screens, with "+N" | 10 → 14 px |
| V4 | Small photo-overlay clock (4) | Overlay clock `max(3.5rem, 17vmin)` | 66 → 102 px (1024×600) |
| V5 | Weak contrast over light photos (5) | Stronger text shadow + soft radial scrim behind the clock | 800×480: 53 → 82 px and readable over sky |
| V7 | Touchscreen network (A2) | Badge for "No internet" and "Phones can't connect" next to "Offline"; Wi-Fi panel shows internet and Tailscale state and the Tailscale address; the panel's buttons no longer fall off a 600 px screen (sheet body scrolls, Connect beside the field, Back beside the heading, shorter list) | Back/Connect and "Set up from a phone" were cut off → fully visible; `v7-*.jpg` |
| V6 | Secondary labels at 9-11 px (agenda headings and times, month weekday row, AM/PM, checklist counts, note authors, widget times, weather lows) | Minimum 12-13 px for these labels only; layout unchanged | Smallest text 9 → 12 px; nothing newly clipped (sweep of every scene) |

| V8 | Widgets, found in a 1024×600 sweep of every scene (2026-12-16) | "Emma's birthday**turns 10**" lost its space; the countdown said "1 days" and counted down to bin day (a repeating event); its caption was 12 px | Space restored; "1 day" / "Today"; the default target is the next birthday, anniversary or one-off all-day event, falling back to the next holiday; caption ≥ 15 px |

### Product additions (same patch, same copy)

Screenshots: `docs/screenshots/product/`.

| Addition | What it does |
|---|---|
| **Phone preview** | `display?preview`: the real display, scaled into the phone app. It uses the phone's own session and is read-only (no heartbeat, commands or touch). It appears on Home and Frame, following what the frame reports. The screen editor shows the unsaved draft live, kept in view while you scroll. |
| **Widget appearance** | Each dashboard tile gets a look (Card, Plain, Colour) and a text size (Small, Normal, Large). Both are validated by the backend. Changing a tile's widget keeps its look. |
| **New widgets** | **Weather**: matches production's weather fields (`/api/weather`). **On this day**: photos from earlier years ±3 days (`/api/photos/memories`). The countdown can target the next holiday or a chosen date. Weather and memories are fetched only while such a widget is on screen. |
| **Touchscreen Wi-Fi** | Saved networks reconnect without retyping the password. Forget, and "Disconnect and forget" for the current network, work on the touchscreen (A2: touchscreen or admin only; phones get 403). |
| **Shared household** | Family phones no longer see "This phone", "Change password", "Sign out" or "People & phones"; only the admin does (A1, I6 revised). |

Findings 6 (direction B) and 7 (phone carousel) are design choices and are left for the direction decision (O8).
The fixes go into `frontend/` with milestone I-3 (Svelte display).

## Production display (this repo)

- **Finding P-1:** at 800×480, a busy day's events push the clock 113 px off the top of `/display`. On the
  1024×600 panel it fits. `tests/e2e/test_display.py` records it as a strict expected failure, so it is flagged as
  soon as it is fixed.
- **Finding P-2:** the kiosk shows at most 8 open reminders and gives no hint that more exist. A ninth reminder
  added from a phone does not appear on the display. Suggested fix: a "+N more" line. Found by the new
  phone-to-display workflow test, which therefore starts from an empty list.
- **Proposal:** `/dev/proposals/display` renders the real production template with one extra stylesheet
  ([display-responsive.css](../../app/dev/static/proposals/display-responsive.css)). It scales every size from the
  1024×600 design and stacks the columns in portrait. At 1024×600 it is identical to production, element by element
  (tested), and it fits at 800×480, 1280×720, 1920×1080 and portrait (tested). This replaces the earlier clock-only
  proposal.
- **Adopting it:** paste it into `app/static/display.css`. That is worth doing only if the Svelte display is not
  adopted (I2/I3) or is delayed.
