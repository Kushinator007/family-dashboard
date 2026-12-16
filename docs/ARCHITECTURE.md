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
| Calendar sync (M3) | Reads 1-2 Google calendars via secret iCal URLs into a cache table, read-only. |
| Local calendar (M3) | Events created and edited in the app itself. |
| Backups (M4) | Nightly SQLite `.backup` + media; admin Mac pulls over Tailscale. |

## Hardware and OS
- Raspberry Pi 3B+, 1 GB RAM, 128 GB microSD.
- Raspberry Pi OS (Debian 13 Trixie) 64-bit desktop, labwc/Wayland, hostname `famdash`.
- Display: ROADOM Z3-3 10.1" 1024x600 HDMI, USB touch. **Monitor uses its own 5V/3A adapter**; powering it from the Pi caused a failed first boot.

## Data model
SQLite at `/var/lib/family-dashboard/dashboard.db` (WAL). Migrations: `app/migrations/NNN_*.sql`, tracked in `PRAGMA user_version`.
- Built (M2): users, sessions, tasks, audit_log.
- Planned: events, calendar_sources, calendar_cache, media, settings.
Times stored in UTC. Health data (Phase 4) goes in separate per-user tables with consent.

## Networking
- App listens on 127.0.0.1 only.
- Admin: Tailscale (plain OpenSSH over the tailnet; Tailscale SSH is off).
- Parents: `https://famdash.local` on the home Wi-Fi via Caddy (ports 80/443). The app itself still listens only on 127.0.0.1:8000.
- Kiosk vs phone: kiosk = localhost client **without** `X-Dashboard-Via`; kiosk routes (`/display*`) refuse everything else.
