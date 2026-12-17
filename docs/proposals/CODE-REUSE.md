# Code reuse: both codebases, feature by feature

_Updated 2026-12-16. Production: `family-dashboard` `main` @ `df415a5` (v0.10.0, Pi-verified). Original:
`pi-display-ui` `familyframe` @ `0700ccc` (workstation-tested, never modified). The per-file plan with adaptations,
tests and order is in [INTEGRATION-PLAN.md](INTEGRATION-PLAN.md) §5. This page is the inventory._

**Default: reuse.** Each concept keeps the more complete implementation. Something is rewritten only for a reason
stated in its row.

Verdicts: **Production** = keep this repo's (Pi-verified) · **Original** = bring the original's, adapted ·
**Both** = combine · **Defer** = optional later · **New** = exists in neither.

## Feature inventory

| Feature | Production (`main`) | Original | Verdict | Plan |
|---|---|---|---|---|
| Clock and date | ✅ large clock, Pi-verified | ✅ digital, analog, minimal, agenda, night | Original (more styles) | F13 |
| Reminders: time, repeat, show-from, important, assignee, snooze | ✅ M2, M5, M9, 0.10; live family data | ❌ (lists only) | Production | F11 (JSON + Svelte card) |
| Timed pop-up alerts with chime | ✅ M9 | ❌ | Production behaviour, ported into the Svelte display | F13 |
| Shopping lists, checklists | ❌ | ✅ tick on frame or phone | Original | F7 |
| Notes, messages to the frame | ❌ | ✅ | Original | F7 |
| Local calendar | ✅ events, owner | ✅ calendars, categories, RRULE, birthdays, event reminders | Original model; production events migrated | F8, migration 011 |
| Google calendar (read-only iCal) | ✅ M3, systemd timer | ❌ | Production, shown as a read-only calendar | F8 |
| Photos | ✅ wallpaper, 1280×800, fill/fit | ✅ albums, derivatives, dedupe, captions, storage policy | Original; production photos re-ingested | F9, migration 012 |
| Weather | ✅ Open-Meteo, timer | ❌ | Production + a new Svelte widget | F12 |
| Night mode | ✅ dim overlay, hours | ✅ schedules, night clock | Both: original's schedule, production's dimming level | F10 |
| Dashboards, layouts, widgets, rotation | ❌ | ✅ 6 layouts, 12 widgets, screen editor | Original | F10, F13 |
| Themes, appearance | ❌ | ✅ themes, accents, fonts, UI scale | Original | F13 |
| Live sync | htmx polling (20-120 s) | ✅ SSE | Original | F4 |
| Accounts and login | ✅ CLI users, scrypt, CSRF form field, throttling | ✅ roles, pairing, sessions list, CSRF header | Both: original's model, production's rules (I6) | F5, migration 009 |
| Phone UI | ✅ Jinja forms (works without JS) | ✅ Svelte PWA, 18 pages | Original after parity (I4) | F14, F16 |
| HTTPS for phones | ✅ Caddy + local CA | `tailscale serve` (optional) | Production | n/a |
| Admin status page | ✅ :8090 over Tailscale | ✅ system page in the phone app | Production | n/a |
| Kiosk, watchdog, nightly restart | ✅ verified (power-cut tests) | ✅ written for Pi OS Lite, unverified | Production | C7, C8 |
| Backups | ✅ nightly + Mac pull | ✅ snapshots, verified restore | Production; restore-from-file is O4 | F19 |
| Deploy, rollback | ✅ `deploy.sh` | ✅ `update.sh` (unverified) | Production | n/a |
| Brightness, screen power | ❌ | ✅ via root helper | Defer (O2, without sudo) | n/a |
| Wi-Fi setup, hotspot | ❌ | ✅ simulated | Defer (O3) | n/a |
| Systemd memory limits | ❌ | ✅ `MemoryMax`, `OOMScoreAdjust` | Original's lines, values from the benchmark | F17 |
| Dev tools: simulator, demo data | ✅ studio, demo states (this branch) | ✅ `/dev/simulator`, demo generator | Production's studio; original's mock events move in | C22 |

## Tests

| Suite | Count | Verdict |
|---|---|---|
| Production unit tests (`tests/`) | 77 upstream + 13 dev | Keep; adapted where a table changes (calendar, photos) |
| Production browser tests (`tests/e2e/`, this branch) | 38 | Keep |
| Original backend | 84: auth 18 (more with parameters), calendar 10, helper 7, persistence/backup/network 12, photos 14, program sync 12, others | Bring with each component into `tests/ff/` (the helper and network tests only with O2/O3) |
| Original e2e (`sync.spec.mjs`, Node) | 5 | Rewrite in Python Playwright: one browser toolchain |

## Not reused, and why

| Original component | Why not |
|---|---|
| Pi OS Lite installer, `familyframe-kiosk.service`, labwc config | The desktop kiosk is verified on the Pi (power-cut tests) |
| `0.0.0.0:80` listener, LAN switch middleware | Caddy and the 127.0.0.1 rule are approved; S1 in [SECURITY-REVIEW.md](SECURITY-REVIEW.md) |
| `ff-helper` + sudoers | `NoNewPrivileges` stays on; O2/O3 would use narrower mechanisms |
| Its migration runner | One runner (production's); its schema arrives as migrations 009+ |
| Daily in-app DB snapshot | The nightly backup already covers it |
| `/dev/simulator`, `/dev/display-token` | The dev wrapper and studio cover them; the kiosk is identified by `is_local()` |
