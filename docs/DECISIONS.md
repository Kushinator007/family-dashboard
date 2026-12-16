# Decisions

Newest first. Only entries marked **Approved** are binding.

| Date | Decision | Status | Why / alternatives rejected |
|---|---|---|---|
| 2026-12-15 | Allow an explicit, opt-in LAN mode for the **dev** server (`scripts/dev.py --lan`) so a real phone can open the workstation's dev app | **Proposed, not implemented** | Needed to test the phone view on a real phone before M2 reaches the Pi. Conflicts with the CLAUDE.md rule "never run a dev server on a network interface", so it needs Anton's decision. Would bind to the LAN only when the flag is given, print a warning, and serve simulated data only. Alternative: phone-sized browser windows (`/dev/phone`, DevTools) only. |
| 2026-12-15 | Optional workstation-only browser-test tooling: Playwright (Python) + axe-playwright-python in `requirements-e2e.txt` | **Proposed** (in use on `familyframe-dev`) | Real-browser tests, screenshots and accessibility checks. Never installed on the Pi; tests skip when absent. Storybook rejected: it needs Node and a build step, and Jinja templates aren't its components. Visual pixel-diffing deferred: fonts differ per OS, so it needs a fixed environment (e.g. a Linux CI runner). |
| 2026-12-15 | Development-only module `app/dev` (simulator, phone preview, gallery, simulated-hardware API), mounted only when `FAMILY_DASHBOARD_DEV=1`, plus `app/hardware.py` (read-only device readings / in-memory simulation) | **Proposed** (in use on `familyframe-dev`) | Lets us develop and test without the Pi. No new dependencies, no change to what the Pi serves (`/dev/*` is 404 there; tested). Alternative: separate dev app or a mock HTML copy of the UI (rejected: drifts from the real thing). |
| 2026-12-16 | Admin SSH uses OpenSSH keys over Tailscale; Tailscale SSH disabled | Approved (setup) | Tailscale SSH closed sessions under default policy; plain key auth already worked and is simpler. |
| 2026-12-15 | 64-bit Raspberry Pi OS (Trixie) desktop | Approved | Long-term support and library availability (voice/ML) outweigh small RAM cost. 32-bit considered. |
| 2026-12-15 | Users: two parents on iPhones (family role); Anton admin only | Approved | |
| 2026-12-15 | Parents use the home LAN; admin uses Tailscale | Approved | Least friction for parents; no Tailscale app on their phones. Tailscale-for-all and public tunnels rejected. |
| 2026-12-15 | Calendar: editable local calendar in the app + read-only display of 1-2 Google calendars via secret iCal URLs | Approved | Google Calendar API OAuth in Testing mode expires refresh tokens after 7 days; two-way sync not needed. |
| 2026-12-15 | Core stack: Chromium kiosk, FastAPI + Jinja + htmx, SQLite, systemd, Tailscale; no Docker | Approved | Flask equally viable; SPA + FullCalendar too heavy for 1 GB; Postgres and containers add cost without benefit. |
| 2026-12-15 | Off-device backups: admin Mac pulls nightly backups over Tailscale | Approved | Encrypted cloud bucket considered. |
| 2026-12-15 | Monitor powered by its own adapter, not from the Pi's USB | Approved | Pi 3B+ USB budget ~1.2 A; monitor adapter is 3 A; first boot failed under Pi power. |
