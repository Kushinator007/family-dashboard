# Family Dashboard

A Raspberry Pi 3B+ touchscreen dashboard for a family home: clock, date, photo
background, calendar and reminders, editable from family members' iPhones on the
home Wi-Fi and administered remotely over Tailscale.

**Status:** Milestone 2 (reminders from the phone). See [docs/ROADMAP.md](docs/ROADMAP.md).

## How it fits together

- One small Python app (FastAPI + Jinja templates) runs on the Pi as a systemd service, bound to `127.0.0.1:8000`.
- Chromium runs full-screen (kiosk) on the touchscreen, showing `/display`.
- Data lives in SQLite under `/var/lib/family-dashboard` (from Milestone 2). Never in Git.
- Family phones use `https://famdash.local` on the home Wi-Fi through Caddy (see [docs/IPHONE_SETUP.md](docs/IPHONE_SETUP.md)); the admin reaches the Pi over Tailscale.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Develop on the Mac

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest                      # run tests
DASHBOARD_DB=/tmp/dev.db .venv/bin/uvicorn app.main:app --reload   # http://127.0.0.1:8000/display
```

## Install / update on the Pi

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Documentation

| File | What it holds |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Approved architecture and component responsibilities |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Decision log with rationale |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Phases, milestones, current status |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Pi setup, updates, recovery |
| [docs/SECURITY.md](docs/SECURITY.md) | Access control, secrets, data handling |
| [CLAUDE.md](CLAUDE.md) | Working rules for Claude Code |
