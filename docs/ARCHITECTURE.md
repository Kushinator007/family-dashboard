# Architecture

Status: approved 2026-12-15 (core stack). Source brief: Phase 0 architecture brief (Claude Doc).

## Overview

```mermaid
flowchart LR
  subgraph Pi["Raspberry Pi 3B+ (parents' home)"]
    K["Chromium kiosk (labwc/Wayland)"] -->|http://127.0.0.1:8000| APP
    CAD["Caddy :80/:443 (local CA)"] -->|127.0.0.1:8000 + X-Dashboard-Via| APP
    APP["FastAPI + Jinja + htmx (uvicorn, systemd)"] --> DB[(SQLite /var/lib/family-dashboard)]
    SYNC["Calendar sync (systemd timer)"] --> DB
    BK["Nightly backup (systemd timer)"] --> DB
  end
  GC["Google Calendar secret iCal URLs"] -->|outbound HTTPS| SYNC
  PP["Parents' iPhones"] -->|https://famdash.local| CAD
  AM["Admin Mac"] -->|Tailscale: SSH, admin UI| Pi
  GH["Private GitHub repo (code + docs)"] -->|git pull| Pi
```

## Components
| Component | Responsibility |
|---|---|
| Kiosk view `/display` | Glanceable, touch-friendly screen at 1024x600. Tick tasks; no settings. |
| Family view `/tasks` (M2) | Mobile pages for parents: add, edit, complete, delete reminders. Login once per phone. Calendar and wallpaper later. |
| Caddy (M2) | HTTPS on the LAN with its own local CA (`deploy/caddy/Caddyfile`). Serves the CA cert at `http://famdash.local/ca.crt`; everything else redirects to HTTPS. Adds `X-Dashboard-Via: lan` so the app can tell phones from the kiosk. |
| Admin view `/admin` (later) | Users, calendar sources, health, backups. Tailscale only. |
| Kiosk watchdog | `deploy/kiosk/kiosk.sh`: clears stale Chromium locks, relaunches on exit, restarts Chromium if `/display` stops pinging `/api/v1/display/ping` for 75 s. |
| Calendar sync (M3) | `app/calsync.py` via `family-dashboard-calsync.timer` (every 15 min): fetches Google secret iCal URLs from `/etc/family-dashboard/secrets.env`, expands recurrences 30 days ahead, replaces `calendar_cache`. On failure keeps the old copy and records the error (never the URL). |
| Local calendar (M3) | `/calendar` on phones: add, edit, delete events (all-day or timed, for one person or everyone). Google events shown read-only. Kiosk shows the next 5 items for 3 days under the clock. |
| Backups (M4) | Nightly SQLite `.backup` + media; admin Mac pulls over Tailscale. |

## Development-only components (proposed, see DECISIONS)
Not deployed behaviour: `app/dev/server.py` is a separate ASGI app for workstations that wraps the unchanged
production app and adds `/dev/*` pages (studio, simulator, phone preview, gallery), demo data and a
simulated-hardware API. The systemd unit runs `app.main:app`, which never imports `app.dev` (tested).
`app/hardware.py` gives one interface for system readings: read-only on the device, in-memory when simulated.
`scripts/reference.py` can run the original FamilyFrame implementation beside it for comparison (dev only).
Details: `docs/DEVELOPMENT.md`.

## Proposed: one product with the original FamilyFrame (not approved)
The proposed target is one `app.main` process and one SQLite DB, migrated forward. It reuses the original's API
modules and its prebuilt Svelte display and phone app, inside this deployment, network model, watchdog and backups.
Plan, conflicts and milestones: `docs/proposals/INTEGRATION-PLAN.md`. Decisions I1-I6: `docs/DECISIONS.md`.

## Hardware and OS
- Raspberry Pi 3B+, 1 GB RAM, 128 GB microSD.
- Raspberry Pi OS (Debian 13 Trixie) 64-bit desktop, labwc/Wayland, hostname `famdash`.
- Display: ROADOM Z3-3 10.1" 1024x600 HDMI, USB touch. **Monitor uses its own 5V/3A adapter**; powering it from the Pi caused a failed first boot.

## Data model
SQLite at `/var/lib/family-dashboard/dashboard.db` (WAL). Migrations: `app/migrations/NNN_*.sql`, tracked in `PRAGMA user_version`.
- Built: users, sessions, tasks, audit_log (M2); events, calendar_cache, calendar_sync (M3).
- Event times are naive local time of the Pi (`YYYY-MM-DDTHH:MM`, or a date for all-day).
- Planned: media, settings.
Times stored in UTC. Health data (Phase 4) goes in separate per-user tables with consent.

## Networking
- App listens on 127.0.0.1 only.
- Admin: Tailscale (plain OpenSSH over the tailnet; Tailscale SSH is off).
- Parents: `https://famdash.local` on the home Wi-Fi via Caddy (ports 80/443). The app itself still listens only on 127.0.0.1:8000.
- Kiosk vs phone: kiosk = localhost client **without** `X-Dashboard-Via`; kiosk routes (`/display*`) refuse everything else.
