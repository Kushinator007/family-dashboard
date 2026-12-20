# CLAUDE.md

Instructions for Claude Code working in this repository.

## What this is
A Raspberry Pi 3B+ (1 GB RAM) family dashboard. Read `docs/ARCHITECTURE.md` and
`docs/DECISIONS.md` before changing anything structural.

## Hard rules
- **Architecture changes need approval.** Don't add frameworks, databases, services,
  containers or new runtime dependencies without a new entry in `docs/DECISIONS.md`
  approved by the right person (see `docs/GOVERNANCE.md`): for the famdash Pi and its deployment
  branch `famdash-live`, the device owner (Zach); for the shared `main` branch, a PR reviewed by Anton.
  Record who approved; never write that someone approved who didn't. Propose first; don't implement speculatively.
- **No personal data or secrets in Git.** No databases, photos, calendar URLs, tokens,
  family names or health data. Secrets live in `/etc/family-dashboard/secrets.env` on the Pi.
- **The app binds to 127.0.0.1 only.** LAN traffic goes through Caddy, which sets `X-Dashboard-Via: lan`. Never expose uvicorn directly or run a dev server on a network interface. Kiosk routes must keep using `require_local`.
- **Every state-changing phone route checks the CSRF token.** Add a test for each new route.
- **Keep the Pi light.** Server-rendered HTML + htmx + small vanilla JS. No SPA frameworks,
  no build step, one Chromium tab. Measure memory on the Pi when adding display features.
- **Commands:** label every command with where it runs (Mac or Pi). Give Pi commands as single lines.

## Layout
```
app/            FastAPI app (main.py), templates/, static/
deploy/         systemd units and kiosk launcher
scripts/        Pi setup and maintenance scripts
tests/          pytest tests
docs/           architecture, decisions, roadmap, deployment, security, moving
scripts/        pi-setup (install), deploy (update+rollback), backup, health
```

## Commands (Mac)
- Tests: `.venv/bin/python -m pytest` (uses a throwaway DB via `DASHBOARD_DB`)
- Run locally: `DASHBOARD_DB=/tmp/dev.db .venv/bin/uvicorn app.main:app --reload` → http://127.0.0.1:8000/display
- Add a local user: `DASHBOARD_DB=/tmp/dev.db .venv/bin/python -m app.manage add-user Test`
- Dev environment with simulator and demo data (Mac or Windows): `python scripts/dev.py` → http://127.0.0.1:8000/dev (see `docs/DEVELOPMENT.md`)
- Browser tests need `requirements-e2e.txt`; they are skipped without it.

## Workflow
- `famdash-live` is what runs on the famdash Pi (Zach approves what goes there and deploys it).
  `main` is the shared branch: work on branches, open a PR, Anton reviews, merge when tests pass.
- Every change that alters behaviour, setup or decisions updates the matching doc in `docs/`.
- At the end of a working session, update `docs/ROADMAP.md` status.

## Full-screen modes
Read `docs/MODES.md` before working on a mode. Build one mode per branch/PR. Only admins switch modes.
