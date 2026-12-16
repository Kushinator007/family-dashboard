# FamilyFrame: review and decisions for Anton

_Prepared 2026-12-16 on branch `familyframe-dev`. Nothing here is approved or deployed. The Pi still runs `main`._

## TL;DR

- Zach has a separate, much further-along implementation of the same product: **pi-display-ui**, branch
  `familyframe`. It's built on FastAPI and stdlib SQLite, has 84 backend tests and 5 end-to-end tests (all re-run
  and passing on 2026-12-16), and it has **never run on a Pi**.
- Our repo has the opposite strengths. The Pi bring-up, kiosk and service are **verified on the device**, and the
  app is a placeholder clock.
- **Recommendation:** keep this repo, its Pi setup and its governance. Bring in the original's backend and tests
  (same approved stack). Also bring in its prebuilt Svelte frontend, **if** a 24-hour measurement on the Pi
  (P7-gate) shows it stays within the RAM budget. That avoids rewriting about 6,500 lines of tested UI in Jinja.
- **Decisions needed:** 12 proposals in [DECISIONS.md](../DECISIONS.md#proposed-awaiting-anton). The
  [Decisions](#decisions-to-approve) section below explains each with options. Three of them amend approved rules:
  P7 (frontend stack), P10 (LAN listener) and P11 (privileged helper).
- **See it yourself:** `python scripts/dev.py --reference`, then open http://127.0.0.1:8000/dev/studio
  ([DEVELOPMENT.md](../DEVELOPMENT.md#reference-instance)).

## 1. The intended product

A self-contained household display on the Pi 3B+ touchscreen, run by the family from their phones, with no cloud
service.

- **Frame:** clock and date (digital, analog, night); photo slideshow and albums; month, week and agenda calendar;
  notes; checklists you can tick on the screen; combined dashboards; several display modes with automatic rotation
  and time-of-day schedules; themes; night mode; messages from the phone.
- **Phone app:** see what's on the frame and change it; upload and delete photos; manage albums; add and edit
  events; notes and lists; layouts, schedules, appearance and brightness; users and permissions; basic health;
  backups; Wi-Fi where appropriate.
- **System:** local data only; works offline; starts and recovers on its own; private remote admin over Tailscale;
  usable by non-technical parents.

The approved roadmap covers part of this: reminders (M2), calendar (M3) and hardening (M4). The rest is proposal P5.

## 2. The two implementations

| | **family-dashboard** (this repo, `main`) | **pi-display-ui** (`familyframe` branch) |
|---|---|---|
| State | Milestone 1: clock page, verified on the Pi | Feature-complete on a workstation (its M1-M5); **never run on a Pi** |
| Backend | FastAPI + Jinja, 1 file | FastAPI, ~5,000 lines: routers, services, stdlib `sqlite3` (WAL), numbered SQL migrations |
| Frontend | 1 Jinja page, ~1 KB of JS | Svelte 5 + TypeScript + Vite, ~6,500 lines; built to static files (display ~158 KB JS raw / 55 KB gzip) |
| Data model | none yet (planned M2) | 17 tables: users, sessions, pairing, settings, albums, photos, calendars, events, notes, lists, messages, scenes, schedules, overrides, log… |
| Auth | none yet (planned: parent login, CSRF) | admin / member / display roles; scrypt; hashed session tokens; CSRF header; 6-digit setup code; QR pairing |
| Real-time | none | Server-Sent Events, invalidation-style, heartbeat and reconnect |
| Hardware | `app/hardware.py` (added this branch): read-only device readings + simulation | `hardware/` base, mock, pi: brightness (sysfs / DDC / software), screen power, network via helper |
| Privileges | service is fully sandboxed (`NoNewPrivileges`, `ProtectSystem=strict`) | root helper `ff-helper` via sudoers with 15 validated verbs (Wi-Fi, hotspot, reboot, brightness, time…) |
| Network | 127.0.0.1:8000 only | 0.0.0.0:80 (`CAP_NET_BIND_SERVICE`); avahi; optional `tailscale serve` |
| OS / kiosk | Pi OS **desktop** Trixie, labwc autostart → `kiosk.sh` (**verified**) | Pi OS **Lite**, own `familyframe-kiosk.service` running labwc + Chromium as `ffkiosk` (unverified) |
| Updates | `git pull` + setup script | release tarballs, `update.sh` with health check and automatic rollback (unverified) |
| Backups | planned: Mac pulls nightly over Tailscale | snapshots, verified restore, daily DB snapshot, download (tested) |
| Calendar | approved: local + read-only Google iCal | local with recurrence, birthdays, reminders; **no iCal import yet** |
| Tests | 16 unit + 37 browser (this branch) | 84 backend + 5 end-to-end (re-run here: all pass) |
| Docs | architecture, decisions, deployment, security | plus user guide, admin guide, backup, hardware, performance budget, design system |

**What's compatible:** FastAPI, SQLite, systemd, Chromium on labwc, Tailscale for admin, no Docker, privacy
stance, Python 3.11+ (Trixie ships 3.13), and the user model (parents → `member`, Anton → `admin`, kiosk → `display`).

**Where the original conflicts with approved decisions:** the Svelte build (vs Jinja + htmx, no build step);
binding to the LAN on port 80 (vs 127.0.0.1); a sudo helper (vs a fully sandboxed service); Pi OS Lite (vs the
installed desktop); no iCal import yet (vs approved).

## 3. Strategies compared

- **A, continue as planned:** build everything in Jinja + htmx from scratch; use the original only as inspiration.
- **B, selective reuse:** keep our Pi setup and the Jinja + htmx frontend. Port the original's backend, schema and
  tests; rewrite its UI as server-rendered templates.
- **C, broader reuse:** like B, but also ship the original's Svelte frontend as prebuilt static files.

| | A | B | C |
|---|---|---|---|
| Implementation effort | Largest: everything (~5k backend + ~6.5k UI lines) written again | Medium: backend ported; ~6.5k UI lines rewritten as templates + JS | Smallest: integrate and adapt; most work is wiring and Pi validation |
| Code reuse | Ideas only | Backend + 84 tests + CSS/design tokens | Backend + tests + UI + design system + e2e flows |
| Long-term maintainability | One simple stack, but untested new code | Two styles (htmx partials + vanilla JS for live widgets) | One typed component model, tested; adds Node + a build on the workstation |
| Collaboration | Familiar to Anton | Familiar to Anton | Zach knows it; Anton learns Svelte (small, plain HTML/CSS-like syntax) |
| User experience | Unknown until built | Likely close to C, but rebuilt by hand; live widgets and the screen editor are harder in htmx | Already built and reviewable today in `/dev/studio` |
| Frontend complexity | Low per page, grows with interactivity | Medium | Medium (compiled, no runtime virtual DOM) |
| Backend resources | Similar | Similar | Similar. Measured on the workstation: ~52 MB private (Pillow loaded) vs ~22 MB for today's clock app |
| Browser resources | Similar for the same content | Similar for the same content | Measured at 1024×600: dashboard JS heap 2.7 MB, 898 DOM nodes; clock page 0.9 MB, 31 nodes. Chromium's own baseline dominates either way |
| Production dependencies | + Pillow, dateutil (needed by any option) | same | same (Svelte compiles away; nothing extra on the Pi) |
| Offline | Must be designed in | Must be designed in | Designed in: local clock, SSE reconnect, cached data, "time unsynced" handling |
| Pi performance risk | Lowest bytes, but unbuilt | Low | Unmeasured: 158 KB JS parse on a Cortex-A53, roughly 10× slower than the workstation. **Hence P7-gate** |

**Why the approved "SPA too heavy" concern may not apply:** it was made against "SPA + FullCalendar". Svelte compiles
to small vanilla JS with no virtual DOM. The original also rejects FullCalendar and uses a hand-written month grid.
The memory cost on the device comes from what's on screen (photos, DOM nodes), which is the same whatever renders it.
This is still a workstation measurement, so the gate below exists to test it on the real Pi.

## 4. Recommendation

**C, staged and gated:**

1. **Now (dev only):** keep the reference instance and studio, so both of us can review the real UI without a Pi.
   Done on this branch.
2. **P7-gate, a Pi measurement spike (half a day, needs your go-ahead to touch the Pi):** run the reference display in
   the existing kiosk for 24 hours with the household dashboard and photo rotation. Record RAM (target < 70%, the
   M1 acceptance check), CPU temperature, swap, and photo transition smoothness, then put the numbers in
   PERFORMANCE_BUDGET. If it fails, fall back to B. The backend work in step 3 is useful either way.
3. **Phase 1:** port the backend foundation and tests into this repo; keep our deployment (P12). Deliver the first
   complete workflow end to end on the Pi.
4. Continue phase by phase (§7). Every phase ends with a check on the real device.

## 5. Decisions to approve

Each has a recommended option. Approving the recommendation is enough; amend anything you disagree with.

| ID | Question | Options | Recommended | Why |
|---|---|---|---|---|
| P1-P3 | Dev tooling on this branch (dev module, browser tests, reference instance) | approve / reject | Approve | Dev-only, no Pi impact (`/dev/*` is 404 on the Pi; tested) |
| P4 | Dev server on LAN for real-phone tests | approve / defer | Approve for Phase 1 | Needed once the phone app exists; explicit flag, warning, simulated data only |
| P5 | Product scope | (a) full FamilyFrame list at once, (b) phased (§7), (c) current roadmap only | (b) | Complete workflows first; Wi-Fi/hotspot last |
| P6 | Reuse the original backend | approve / rewrite | Approve | Already the approved stack; 84 tests; saves the most time |
| P7 | Frontend | (a) Svelte prebuilt, (b) Jinja + htmx rewrite | (a), **if P7-gate passes** | ~6.5k tested UI lines; no Node on the Pi; measured browser cost is small |
| P8 | Runtime deps | Pillow, python-dateutil, segno (+ optional pi-heif) | Approve | Pillow was already anticipated in SECURITY.md; all pure Python or with aarch64 wheels |
| P9 | Sync and auth model | SSE + roles/CSRF/pairing as in the original | Approve | No new dependency; matches "parent login, CSRF" in M2 |
| P10 | How phones reach the Pi | (a) `0.0.0.0:80` with `CAP_NET_BIND_SERVICE`, (b) `0.0.0.0:8000`, (c) reverse proxy | (b) | Parents pair by QR code, so the port never needs typing; no extra capability; kiosk stays on loopback. You'd update the 127.0.0.1 rule in CLAUDE.md and SECURITY.md |
| P11 | Privileged actions from the app | (a) none, SSH only, (b) helper, phase-1 verbs, (c) full helper incl. Wi-Fi + hotspot | (b) now, (c) after Pi tests | Reboot, screen power and brightness are needed for night mode and health; Wi-Fi changes are risky remotely at the parents' home. Note: sudo needs `NoNewPrivileges` off; alternative is a polkit rule or systemd path unit |
| P12 | Deployment | keep desktop Trixie + `kiosk.sh` + `git pull`; commit built `frontend/dist` until M4 release archives | Approve | Verified on the device; no Node on the Pi; release/rollback (the original's `update.sh`) arrives with M4 |

Also open, but not needed yet: the product name (**FamilyFrame** in the UI, repo and service names unchanged?),
and whether Google iCal import uses dateutil only or adds `icalendar` (decide in Phase 2).

## 6. What gets reused

Details per file: [CODE-REUSE.md](CODE-REUSE.md). Summary:

- **Transfer as is (with tests):** SQL schema + migration runner, auth/sessions/CSRF/pairing, settings, SSE event
  bus, calendar + recurrence, notes/lists/messages, photo pipeline, display program (scenes, schedules,
  overrides), backups/restore, demo data generator, design tokens + fonts. With P7: the whole Svelte UI.
- **Adapt:** config (paths `/var/lib/family-dashboard`, env names), `main.py` (merge with ours; keep `/display`
  and `/healthz`), hardware layer (the original's replaces our simpler `app/hardware.py`; our simulator drives
  its mock), helper (subset of verbs), systemd hardening ideas (memory limits, OOM scores, watchdog), Chromium
  flags.
- **Keep ours, don't transfer:** Pi OS Lite installer, kiosk systemd service, labwc config; the desktop kiosk
  is verified. The original's simulator page also stays out: `/dev/studio` covers it.
- **Genuinely new:** read-only Google iCal (approved, missing from the original), `/healthz` compatibility, Python
  port of the 5 Node end-to-end tests (one test toolchain).

## 7. Proposed roadmap

Each phase ends with one complete workflow working on the real Pi. This replaces M2-M4 if approved; M1 stays as is.

| Phase | Delivers | Workflow that must work end to end | Approval | Reuse |
|---|---|---|---|---|
| 0 Agreement | P1-P12 decisions; P7-gate measurement on the Pi | n/a | needs decisions | n/a |
| 1 Foundation (≈ M2) | DB + migrations, auth, pairing, settings, SSE; lists and notes; phone app shell; LAN listener | Pair a phone by QR → add "Milk" to groceries → it appears on the frame → tick it on the screen → phone updates | M2 approved; P6-P10 | auth, notes/lists, settings, events + tests |
| 2 Calendar (≈ M3) | Events, recurrence, birthdays, agenda/month/week; read-only Google iCal | Add a weekly event on the phone → correct on the frame across a DST change | M3 approved | calendar + tests; iCal new |
| 3 Photos | Upload, albums, slideshow, photo-with-clock | Upload an iPhone photo → on the frame in ≤ 6 s | P5, P8 | photos pipeline + tests |
| 4 Display modes | Scenes, dashboards, rotation, schedules, night mode, messages, themes | Night schedule dims the screen at 22:00; message from the phone shows on the frame | P5 | program, scenes + tests |
| 5 Reliability (≈ M4) | Helper (phase-1 verbs), health page, watchdog, backups + restore, release/rollback | Pull power mid-upload → recovers; failed update → rolls back; Mac pulls backup | M4 approved; P11 | backup, update.sh, watchdog + tests |
| 6 Device setup | Wi-Fi from the phone/touchscreen, setup hotspot, users and permissions UI, polish | Wrong Wi-Fi password → automatic rollback; router off → hotspot | P11(c) | network service, helper verbs |

Deliberately not on this roadmap: weather, voice, sensors, wearables (Phases 3-4 of the old "later" list stay later).

## 8. Performance considerations

- Chromium dominates RAM: 526 of 904 MiB were used right after boot with today's clock. Each phase must re-check the
  "< 70% after 24 h" acceptance target on the device.
- The original's budget (its PERFORMANCE_BUDGET.md): server ≤ 120 MB with a `MemoryMax=400M` hard cap; Chromium ≤ 450
  MB; nightly page reload; watchdog restarts the browser below 70 MB available. These are estimates; it was never
  measured on a Pi.
- Photos: derivatives are made once at upload (JPEG `draft()` decode); a 96 px pre-blurred backdrop is used because the
  Pi can't afford CSS blur; only opacity and transform animate.
- SD card: WAL with `synchronous=NORMAL`; session `last_seen` written hourly; journald capped. Compatible with our
  plans.

## 9. Visual direction (for Zach and you to decide later)

Four directions, rendered from the original's real screens with only appearance settings changed:
[/dev/directions](http://127.0.0.1:8000/dev/directions) or `docs/screenshots/directions/`. **A** warm cream with a
serif face (the original's default), **B** modern light/dark sans, **C** photography-first. Findings to fix when
porting are in [VISUAL-REVIEW.md](VISUAL-REVIEW.md). The production clock stays as is until a direction is chosen; a
drop-in scalable version is ready at `/dev/proposals/clock`.
