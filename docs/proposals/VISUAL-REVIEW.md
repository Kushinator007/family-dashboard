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

## Production clock (this repo)

Unchanged until a direction is chosen. Proposal ready at `/dev/proposals/clock` (`app/dev/static/proposals/clock.css`):

- Identical at 1024×600 (180 px clock, 44 px date; tested).
- Font sizes follow the viewport: `min(calc(100vh * 180 / 600), 26vw)`. One line in portrait and on phones
  (tested at 7 sizes); fills a 1080p screen.
- The clock becomes the page's `<h1>`, fixing the only axe finding. Text is always centred.
- Screenshots: `docs/screenshots/proposal-clock/`.

Adopting it is a one-file CSS change plus the `<h1>`. It's worth doing only if the Svelte frontend (P7) is rejected,
since otherwise the original's clock scenes replace this page.
