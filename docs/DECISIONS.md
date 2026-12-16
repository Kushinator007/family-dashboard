# Decisions

Only the **Approved** table is binding. Proposals live in a separate table until Anton approves,
rejects or amends them; an approved proposal moves to the Approved table with its date.

## Approved

Newest first.

| Date | Decision | Status | Why / alternatives rejected |
|---|---|---|---|
| 2026-12-16 | Admin SSH uses OpenSSH keys over Tailscale; Tailscale SSH disabled | Approved (setup) | Tailscale SSH closed sessions under default policy; plain key auth already worked and is simpler. |
| 2026-12-15 | 64-bit Raspberry Pi OS (Trixie) desktop | Approved | Long-term support and library availability (voice/ML) outweigh small RAM cost. 32-bit considered. |
| 2026-12-15 | Users: two parents on iPhones (family role); Anton admin only | Approved | |
| 2026-12-15 | Parents use the home LAN; admin uses Tailscale | Approved | Least friction for parents; no Tailscale app on their phones. Tailscale-for-all and public tunnels rejected. |
| 2026-12-15 | Calendar: editable local calendar in the app + read-only display of 1-2 Google calendars via secret iCal URLs | Approved | Google Calendar API OAuth in Testing mode expires refresh tokens after 7 days; two-way sync not needed. |
| 2026-12-15 | Core stack: Chromium kiosk, FastAPI + Jinja + htmx, SQLite, systemd, Tailscale; no Docker | Approved | Flask equally viable; SPA + FullCalendar too heavy for 1 GB; Postgres and containers add cost without benefit. |
| 2026-12-15 | Off-device backups: admin Mac pulls nightly backups over Tailscale | Approved | Encrypted cloud bucket considered. |
| 2026-12-15 | Monitor powered by its own adapter, not from the Pi's USB | Approved | Pi 3B+ USB budget ~1.2 A; monitor adapter is 3 A; first boot failed under Pi power. |

## Proposed (awaiting Anton)

Full reasoning, options and evidence: [proposals/FAMILYFRAME-REVIEW.md](proposals/FAMILYFRAME-REVIEW.md).
"In use on `familyframe-dev`" means dev-only tooling already on the branch; nothing proposed here
runs on the Pi.

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| P1 | Dev-only module `app/dev` (simulator, studio, previews, simulated-hardware API) mounted only when `FAMILY_DASHBOARD_DEV=1`, plus `app/hardware.py` | Approve | Proposed 2026-12-15, in use on `familyframe-dev` |
| P2 | Workstation-only browser tests: Playwright + axe (`requirements-e2e.txt`) | Approve | Proposed 2026-12-15, in use on `familyframe-dev` |
| P3 | Dev-only reference instance of the original FamilyFrame (`scripts/reference.py`): git-ignored clone, run on 127.0.0.1:8100; needs Node on the workstation only, to build it | Approve | Proposed 2026-12-16, in use on `familyframe-dev` |
| P4 | Opt-in LAN mode for the **dev** server (`scripts/dev.py --lan`) to test on a real phone | Approve for Phase 1 | Proposed 2026-12-15, **not implemented** (conflicts with the CLAUDE.md dev-server rule until approved) |
| P5 | Product scope: adopt the FamilyFrame feature set as the target, delivered in the phased roadmap | Approve phased scope | Proposed 2026-12-16 |
| P6 | Reuse the original FamilyFrame backend (FastAPI + stdlib SQLite, already the approved stack) and its tests as the basis of this repo's app | Approve | Proposed 2026-12-16 |
| P7 | Frontend: ship the original's Svelte 5 frontend, prebuilt on a workstation (Node never on the Pi), instead of rewriting it in Jinja + htmx. **Amends the approved core stack** | Approve, gated on a Pi measurement (P7-gate) | Proposed 2026-12-16 |
| P8 | New runtime dependencies: Pillow, python-dateutil, segno; pi-heif optional | Approve | Proposed 2026-12-16 |
| P9 | Live updates over Server-Sent Events; auth with admin/member/display roles, scrypt sessions, CSRF tokens, on-screen setup code and QR pairing | Approve | Proposed 2026-12-16 |
| P10 | LAN listener for phones: bind `0.0.0.0:8000` (no extra capability), phones join by QR code; kiosk keeps using 127.0.0.1. **Changes the 127.0.0.1-only rule** | Approve option (b) | Proposed 2026-12-16 |
| P11 | Root helper for privileged actions, phased: reboot, restart kiosk, screen power, brightness, time zone first; Wi-Fi and setup hotspot only after Pi validation | Approve phase 1 verbs only | Proposed 2026-12-16 |
| P12 | Deployment: keep the verified desktop-Trixie kiosk and `git pull` updates; commit the built frontend until release/rollback (M4) replaces that with release archives | Approve | Proposed 2026-12-16 |
