# FamilyFrame: decisions for Anton

_2026-12-16 · branch `familyframe-dev`, synced with `main` @ `df415a5` (v0.10.0) · nothing here is on the Pi._

**Goal:** one product from both codebases. Your production app stays the host, and the original
FamilyFrame (`pi-display-ui` @ `0700ccc`) brings dashboards, lists, notes, albums, pairing, live sync
and its Svelte display and phone app. Nothing is rewritten without a reason.

**To answer:** tick or amend each line below. That's all that's needed to start.

| | Decision | Recommended | Why it's needed | Unlocks |
|---|---|---|---|---|
| ☐ | **I1** One backend, one DB: the original's modules inside `app.main`; migrations 009-013 **add** tables and columns only | Approve | Two apps would mean two logins, two databases, two of everything | Milestone I-1: schema (I-1a), then accounts (I-1b) |
| ☐ | **I6** Accounts: the original's roles, QR pairing and live sync, **inside your network model** (127.0.0.1, Caddy, `is_local()`, Tailscale admin); its loopback trust replaced first (S1) | Approve | Parents pair a phone by QR instead of you running the CLI | I-1b |
| ☐ | **I5** Add `python-dateutil` and `segno` (pure Python) | Approve | Recurrence and QR codes in the reused code | I-1b, I-2 |
| ☐ | **I2** The original's Svelte display and phone app, **built on a workstation**, built files committed; no Node on the Pi. Amends "no SPA, no build step" | Approve | About 6,500 lines of tested UI exist; rewriting them in Jinja would take months | I-3, I-4 |
| ☐ | **I3** The Svelte display goes live only after the Pi benchmark and a 24 h soak ([PI-BENCHMARK.md](PI-BENCHMARK.md)); a failure means fixing the bottleneck, not rewriting | Approve | Only Pi numbers can settle the 1 GB question | I-3 |
| ☐ | **I4** The Svelte phone app replaces your phone pages only after the [parity checklist](INTEGRATION-PLAN.md#10-feature-parity-checklist-before-the-svelte-phone-app-replaces-the-jinja-pages-i4) is complete and the parents have used both for a week | Approve | Your pages stay the fallback until then | I-4, I-5 |

Dev tooling D1-D3 (dev wrapper, browser tests, reference copies) runs only on workstations. Optional ideas O1-O8 can
wait. Both are listed in [DECISIONS.md](../DECISIONS.md).

## What stays exactly as it is

- **Kept as is:**
  - the Pi setup, desktop kiosk, `kiosk.sh`, watchdog, nightly restart and `/healthz`;
  - Caddy, the local CA and Tailscale admin;
  - `deploy.sh` with rollback, backups and the Mac pull;
  - the systemd unit and the 127.0.0.1 binding.
- **Reused, not replaced:** your reminders (time, repeat, show-from, important, pop-up and chime),
  weather, Google iCal sync, the admin page and the audit log. The new UI calls them.
- **Your phone pages** remain the fallback until I4.

## How your data is protected

- **Additive migrations only.** No existing row, id, timestamp or password hash changes.
- **Tested against the real v0.10 schema** in `tests/integration/`, with synthetic data:
  - every existing value is compared row by row after migrating;
  - integrity and foreign-key checks run;
  - a second start changes nothing;
  - a failed or killed migration leaves the previous version;
  - a backup restore returns the exact previous state;
  - **v0.10 still runs on the migrated database**: old passwords, existing sessions, reminders,
    events and photos all work. A code rollback needs no data restore.
- **Before deploying I-1a:** you give us a copy of a backup, not the live file.
  `python -m integration.rehearsal --backup <copy>` migrates a temp copy and reports. Then deploy as
  usual with `deploy.sh`.
- **Nothing in this work touches the Pi.**

## Two small fixes to your code, separate commits, keep or drop

- **`4aa686a`:** `db.migrate()` now runs each migration and its version bump in one transaction.
  Before, a power cut mid-migration left a half-migrated DB, and the next start failed with
  "duplicate column".
- **`8a8393e`:** `tests/test_repeat.py` now closes its connections, so the `gc.collect()` workaround is gone.

Also: `5458388` (Windows-portable `platform.node()`) from the last sync.

## Found in production, not changed

- **P-1:** at 800×480 the clock is pushed off a busy page. The 1024×600 panel is fine.
- **P-2:** the kiosk shows at most 8 open reminders with no "+N more" cue. A ninth is silently
  hidden.
- **Minor:** `auth.verify_password` raises an exception instead of returning False on a corrupted
  hash. Only reachable with a damaged row.

Details are in [VISUAL-REVIEW.md](VISUAL-REVIEW.md). Fixing these is your call.

## How we avoid duplicating work

| Area | Owner | Where |
|---|---|---|
| Production app, Pi, deploy, ops, reminders, weather, iCal | **Anton** | `main` and your branches |
| Integration (`integration/`, later `app/ff/`), dev studio, visual fixes, the original's code | **Zach** | `familyframe-dev`, then `ff/*` PRs into `main` |
| Decisions, merges to `main`, anything on the Pi | **Anton** approves | PR review |

- We merge `main` into `familyframe-dev` whenever you ship.
- Every integration step is a small PR into `main` that you review.
- If you start something in an area above, say so and we'll skip it.

Full workflow: [DEVELOPMENT.md](../DEVELOPMENT.md#collaboration).

## See it

`python scripts/dev.py --reference`, then http://127.0.0.1:8000/dev/studio. It shows:

- your production screens with demo data, with forced states;
- every screen of the original;
- "Compare original / fixes" side by side;
- the phone apps;
- screenshots.

Background and evidence:

- [INTEGRATION-PLAN.md](INTEGRATION-PLAN.md): plan, 24 conflicts, schema, parity checklist;
- [SECURITY-REVIEW.md](SECURITY-REVIEW.md): including the real-Caddy check;
- [CODE-REUSE.md](CODE-REUSE.md);
- [VISUAL-REVIEW.md](VISUAL-REVIEW.md).
