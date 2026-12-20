# Hardware readiness (FamilyFrame product)

Where the unified FamilyFrame product stands before it meets the Pi. Keep this list short and current. Details are
in [proposals/INTEGRATION-PLAN.md](proposals/INTEGRATION-PLAN.md), [proposals/VISUAL-REVIEW.md](proposals/VISUAL-REVIEW.md)
and [proposals/PI-BENCHMARK.md](proposals/PI-BENCHMARK.md).

**Where the work lives.** Production v0.10 (`main`) runs on the Pi and is unchanged. The product work lives in two
places until Anton approves the integration:

- the original FamilyFrame plus `docs/proposals/patches/familyframe-product.patch`, run as `.reference/familyframe-fixes`;
- staged code in `integration/`.

"Tested" below means tested on a Windows workstation with simulated hardware.

Updated 2026-12-16.

## 0. Physical Pi status (updated 2026-12-20)

Levels: **configured** (set on the Pi), **implemented** (code exists), **simulated** (tested on a workstation),
**physically tested** (seen working on the Pi), **validated** (physically tested under failure and over time).

**Deployed (current):** `famdash-live` @ `aaf1e05` (A3 hybrid access, governance) on 2026-12-20 18:56 with `deploy.sh`
after a fresh snapshot (`predeploy/20261220-7124911`); full setup, downtime about 5 s, no rollback. Checked through the
real Caddy from a workstation on the home Wi-Fi and over Tailscale (22/22): HTTPS chain against the Pi's CA on IPv4 and
IPv6; household-password form; forged `X-Dashboard-Via`/`X-Dashboard-Site`/`X-Forwarded-For` give no sign-in, no
`/admin`, no kiosk; `:8090` 403 from the LAN address; throttle blocks one client after 5 tries despite rotating
`X-Forwarded-For` while another client signs in; app logs the phone's real address; Secure+HttpOnly cookie; bad or
missing CSRF refused; household session refused by `/admin` on both sites and by the kiosk routes; household password
useless on the admin site; "sign out all" kills a live session. SSH stays key-only (no password or keyboard-interactive login).
Not yet: a real phone.

**Earlier:** `ff-hardware` @ `7124911` (from `a28b38b`, v0.16.0) on 2026-12-20 17:59. App downtime 5.3 s; kiosk relaunched.
First attempt failed in setup (git `safe.directory` order) and was rolled back from a full snapshot (code, 17 system files,
5,513 file owners/modes) in 19 s; verified identical apart from unreferenced fetched git objects. Snapshot and the
rollback/verify scripts: `/var/backups/family-dashboard/predeploy/` on the Pi (root only).

| Item | Level | Evidence / gap |
|---|---|---|
| Admin SSH (zach, key, sudo) over the LAN | physically tested | Pi host key `SHA256:BktIM8Xf1aLrSeTfYi7XBx2e4uj3A1PL/P1SoItSkz4` (ED25519), identical on name, IP and the Pi's own key file (created 2026-12-13); out-of-band confirmation by Anton pending |
| Any admin can deploy, service isolation kept | physically tested | Checkout `anton:sudo` 2775, `core.sharedRepository=group`, `/etc/gitconfig` safe.directory; `dashboard` user not in sudo, `NoNewPrivileges`, `ProtectSystem=strict` unchanged |
| Admin SSH over Tailscale | not working | Pi is on Anton's tailnet; needs a machine share to Zach |
| Power | physically tested | ~200 under-voltage events/h and ~240 touch resets/h until 2026-12-20 14:23; one boot dip at 14:39; none since; 18:08 boot clean (`0x0`) |
| Backend crash (SIGKILL) | validated | systemd restart, answering in 8.3 s; Chromium untouched; screen unchanged |
| Chromium crash (SIGKILL) | validated | kiosk relaunch 4.4 s, page live 9.4 s, correct screen |
| Frozen page (renderer stopped) | validated, slow | watchdog restart at 85.6 s, page live at 99.6 s (30 s heartbeat, 75 s threshold) |
| Normal reboot | validated | Wi-Fi 43 s, SSH ~43 s, app 48 s, Tailscale 63 s, Caddy 63 s, Chromium 65 s, screen live 99 s; data and code intact |
| Touch after reboot | physically tested | two touchscreen mode changes logged 18:10 (by a person at the Pi) |
| Database backups off the Pi | physically tested | 5 copies on a workstation, all `integrity_check` ok |
| Database restore (isolated) | validated (workstation) | production app on the restored copy; row counts match live |
| Encrypted whole-system bundle | physically tested (sandbox) | built on the Pi into a temp dir, decrypted on a workstation with a throwaway key: DB, config, photos, all SSH host keys, Tailscale state |
| Whole-system rebuild onto a new card | not tested | procedure in DEPLOYMENT.md; needs a spare card and the old Pi powered off |
| External monitoring (M1) | implemented, inactive | heartbeat dry-run on the Pi; needs Anton's approval and an account |
| A1 household site | implemented | Tailnet HTTPS certificates off (Anton's console); `tailnet.env` absent on the Pi |
| A2 touchscreen Wi-Fi | simulated | Not ported to production; polkit rule absent |
| Browser tests | passing | 11 failures on `main` investigated: 3 real defects fixed (blind reloads, portrait clock overflow, version label contrast), outdated expectations updated, 1 obsolete dev proposal marked xfail |

## 1. Implemented and tested locally

| Area | What | Evidence |
|---|---|---|
| Display modes at 1024×600 | Clock (digital, analog, minimal, big date, with agenda, over photo), photos, calendar (month, week, agenda), noticeboard, 6 dashboard layouts, night clock, screen off | Screenshot sweep of every scene; fixes V1-V8 |
| Dashboard customisation | Preset layouts, a widget per section, per-widget look and text size, any number of saved screens, live preview while editing, rotation, time-of-day and day-of-week schedules, night mode per schedule | `tests/e2e/familyframe` (dashboard, preview, schedule and rotation tests); backend tests |
| Widgets (14) | Photos, clock, date, month, agenda, checklist, notes, one note, family message, fixed message, countdown (next big day, next holiday or a chosen date), birthdays, weather*, on this day | Sweep and tests. *Weather shows demo data until it is connected to production's weather service |
| Shared phone website | Preview on Home and Frame, quick controls, photos and albums, calendar, lists and notes, screens, schedules, appearance, device status; one shared content set; no account pages for family phones | Two phones + display share a list live; photo upload reaches the slideshow; calendar event shows on the frame |
| Touchscreen Wi-Fi | Scan, signal, on-screen keyboard, wrong password, out of range, open network, saved network reconnects without retyping, forget / disconnect, set up from a phone (hotspot UI) | Touchscreen Wi-Fi browser test (**simulated hardware**); phones get 403 |
| Offline behaviour | Display keeps running with discreet badges for Offline, No internet, Phones can't connect, Reconnecting; recovers by itself; no browser error page when the app restarts | Browser tests with simulated Wi-Fi, internet and Tailscale failures, and a real backend stop and start |
| Persistence, backup | Data survives restarts; in-app backup and restore round trip | Browser tests |
| Access | A1 household access (Caddy site, auto session, CSRF, admin still needs password); kiosk-only routes; S1 fix | `tests/integration` (12 + rehearsal), access-restriction test |
| Database | Migrations 009-013 additive, v0.10 still runs on the result | `integration/rehearsal.py` on synthetic data |
| Stability (workstation) | Soak: every screen rotating, phone activity, network failures | `scripts/soak_familyframe.py`; results below |
| Release build | Frontend builds reproducibly from the lockfile (byte-identical rebuild, manifest) | `python -m integration.build_frontend --verify` |

## 2. Implemented, needs Linux validation (no Linux on the workstation: no WSL or Docker)

- Python dependencies on Trixie's Python 3.13, arm64 wheels (Pillow), I5's `python-dateutil` and `segno`.
- `systemd-analyze verify` of the units, `shellcheck`, `caddy validate`, app start on 127.0.0.1. A CI workflow for
  all of these is staged at `integration/ci/linux-validation.yml` (not active, never run).
- The household Caddy site with `get_certificate tailscale`. It has only been parsed with `caddy adapt`; fetching a
  certificate needs `tailscaled`.
- `build_frontend --check` on Linux paths, and the rehearsal on a copy of Anton's real backup.

## 3. Needs the physical Pi

- Chromium memory and CPU with the Svelte display, the 24 h soak, and the I3 gate ([PI-BENCHMARK.md](proposals/PI-BENCHMARK.md)).
- The phone preview's cost on the Pi: each open preview is another live-update connection and more photo requests.
- Touch accuracy on the ROADOM panel, the on-screen keyboard and the touch targets; readability across the room on
  the real panel.
- Wi-Fi through NetworkManager with polkit (A2): handing over the password without putting it on a command line,
  saved-network reconnect, auto-reconnect after a router restart, the hotspot on the 3B+ radio, and
  `tailscale status` as a non-root user.
- Brightness and screen power on the real display (O2).
- Tailscale HTTPS certificates, MagicDNS and iPhone VPN On Demand from the parents' phones.
- Power-cut recovery and the deploy and rollback drill with the new migrations.

## 4. Needs Anton's approval

- **A1:** Tailscale household access. It reverses an approved decision.
- **A2:** touchscreen Wi-Fi, using polkit instead of sudo.
- **I6 (revised):** no accounts or pairing.
- **I1-I5:** one database, the Svelte build in the repo, the display gate, the phone app replacing the Jinja pages,
  and two new Python packages.
- **New, small:**
  - **I7:** CSP `frame-ancestors 'self'`, which the phone preview needs (production has `'none'`);
  - **D4:** optional CI service for the Linux checks.

  Checklist: [proposals/FAMILYFRAME-REVIEW.md](proposals/FAMILYFRAME-REVIEW.md).

## 5. Not yet implemented

- **The port itself (milestones I-1 onwards).** There is no unified backend yet. Everything in section 1 runs on
  the original's backend with the patch.
- Production reminders on the Svelte display (reminders card and timed pop-up) and reminder editing in the phone
  app (F11, F13, F14).
- `/api/weather` reading production's weather service (a few lines in the port; the contract is fixed).
- In the Svelte phone app:
  - the household's automatic session (A1);
  - removing the original's sign-in, pairing and "People & phones" pages (they are only hidden from family phones).
- The polkit rule and the ported network service (A2). `hardware/pi.py` still uses the original's sudo helper.
- Packaging the built frontend into `deploy.sh` releases (I2).

## Soak results (workstation, not Pi)

Filled in from `scripts/soak_familyframe.py` runs. See section "Product candidate" in [DEVELOPMENT.md](DEVELOPMENT.md).

Both runs on 2026-12-16 used Edge (Chromium) at 1024×600, every screen rotating at 10 s, and a phone acting every
3 s. The phone added and ticked list items, added notes and messages, uploaded and deleted photos, and switched
screens. Network failures were simulated every 2 minutes.

| Run | Page errors | Listeners | JS heap, first → last quarter | DOM nodes, first → last quarter | Backend memory, first → last quarter |
|---|---|---|---|---|---|
| 45 min, sampled without forcing GC | 0 | 62 → 62 | 5.7 → 6.7 MB | 1,933 → 2,184 | 65 → 74 MB |
| 25 min, GC before each sample | 0 | 62 → 62 | 4.0 → 4.7 MB | 901 → 915 | 64 → 71 MB |
| Same 25 min run, on the Clock screen after GC, start → end | n/a | 62 → 62 | 2.9 → 4.5 MB | 252 → 723 | 62 → 71 MB |

What this shows:

- No errors, no listener build-up, and no stale documents.
- Averaged over the rotation, DOM nodes stay flat.

Open findings:

- **SK-1 (display):** on the same Clock screen, the page holds about 470 more DOM nodes and 1.6 MB more heap after
  25 minutes. This may be caches warming up (month ranges, photo slides) or a slow leak.
  Next: a 4-8 h run on the workstation, and a heap snapshot comparison if the count keeps rising. The display
  already reloads itself nightly at 03:00, which caps any slow leak at a day.
- **SK-2 (backend):** memory rose about 9 MB in 45 minutes, while data grew 3 MB from uploads and messages. It may
  level off (SQLite and Python caches) or keep rising. If it rose at this rate for 24 h it would matter on a 1 GB
  Pi. Same next step as SK-1: the long run will show whether it plateaus.

Workstation numbers are no guide to the Pi's absolute memory or speed (PI-BENCHMARK.md).
