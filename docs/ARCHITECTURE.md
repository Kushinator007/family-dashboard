# Architecture

Status: approved 2026-12-15 (core stack). Source brief: Phase 0 architecture brief (Claude Doc).

## Overview

```mermaid
flowchart LR
  subgraph Pi["Raspberry Pi 3B+ (parents' home)"]
    K["Chromium kiosk (labwc/Wayland)"] -->|http://127.0.0.1:8000| APP
    APP["FastAPI + Jinja + htmx (uvicorn, systemd)"] --> DB[(SQLite /var/lib/family-dashboard)]
    SYNC["Calendar sync (systemd timer)"] --> DB
    BK["Nightly backup (systemd timer)"] --> DB
  end
  GC["Google Calendar secret iCal URLs"] -->|outbound HTTPS| SYNC
  PP["Parents' iPhones"] -->|home Wi-Fi| APP
  AM["Admin Mac"] -->|Tailscale: SSH, admin UI| Pi
  GH["Private GitHub repo (code + docs)"] -->|git pull| Pi
```

## Components
| Component | Responsibility |
|---|---|
| Kiosk view `/display` | Glanceable, touch-friendly screen at 1024x600. Tick tasks; no settings. |
| Family view `/` (M2+) | Mobile pages for parents: reminders, local calendar events, wallpaper. |
| Admin view `/admin` (later) | Users, calendar sources, health, backups. Tailscale only. |
| Calendar sync (M3) | Reads 1-2 Google calendars via secret iCal URLs into a cache table, read-only. |
| Local calendar (M3) | Events created and edited in the app itself. |
| Backups (M4) | Nightly SQLite `.backup` + media; admin Mac pulls over Tailscale. |

## Development-only components (proposed, see DECISIONS)
Not deployed behaviour: `app/dev/` mounts `/dev/*` pages (touchscreen simulator, phone preview, gallery) and a
simulated-hardware API only when `FAMILY_DASHBOARD_DEV=1`, which the systemd unit never sets.
`app/hardware.py` gives one interface for system readings: read-only on the device, in-memory when simulated.
`scripts/reference.py` can run the original FamilyFrame implementation beside it for comparison (dev only).
A proposed integration with that implementation is in `docs/proposals/FAMILYFRAME-REVIEW.md` (not approved).
Details: `docs/DEVELOPMENT.md`.

## Hardware and OS
- Raspberry Pi 3B+, 1 GB RAM, 128 GB microSD.
- Raspberry Pi OS (Debian 13 Trixie) 64-bit desktop, labwc/Wayland, hostname `famdash`.
- Display: ROADOM Z3-3 10.1" 1024x600 HDMI, USB touch. **Monitor uses its own 5V/3A adapter**; powering it from the Pi caused a failed first boot.

## Data model (planned, M2+)
users, sessions, tasks, events, calendar_sources, calendar_cache, media, settings, audit_log.
Times stored in UTC. Health data (Phase 4) goes in separate per-user tables with consent.

## Networking
- App listens on 127.0.0.1 only.
- Admin: Tailscale (plain OpenSSH over the tailnet; Tailscale SSH is off).
- Parents: home LAN access (design in M2; needs auth + LAN listener).
