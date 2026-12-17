# FamilyFrame: decisions for Anton

_2026-12-16 · branch `familyframe-dev`, synced with `main` @ `df415a5` (v0.10.0) · nothing here is on the Pi._

**Goal:** one product from both codebases. Your production app stays the host, and the original
FamilyFrame (`pi-display-ui` @ `0700ccc`) brings dashboards, lists, notes, albums, live sync, Wi-Fi
setup and its Svelte display and phone app. Nothing is rewritten without a reason.

**Product model (Zach):** one shared household appliance. Everyone sees the same content and controls
the same screen. Phones open one website through Tailscale, at home or away, with no account or
password. Wi-Fi is set up on the touchscreen. The frame works fully offline.

**To answer:** tick or amend each line below. That's all that's needed to start.

| | Decision | Recommended | Why it's needed | Unlocks |
|---|---|---|---|---|
| ☐ | **A1** Household access through **Tailscale**: parents install Tailscale, you share `famdash` with their accounts, they open `https://famdash.<tailnet>.ts.net` and are in, with no login. Caddy serves it, Tailscale addresses only. **Reverses** the approved "parents on the LAN" decision; the LAN site stays as a fallback for now | Approve | Remote access for parents, no passwords or CA profiles on phones, one way in instead of two | Milestone A-1 (small, works on v0.10) |
| ☐ | **A2** Wi-Fi on the **touchscreen**, from the original's code; NetworkManager through a **polkit rule** for the `dashboard` user, **no sudo**, `NoNewPrivileges` stays | Approve | A frame that is offline can't be fixed from a phone | Milestone A-2 |
| ☐ | **I1** One backend, one DB: the original's modules inside `app.main`; migrations 009-013 **add** tables and columns only | Approve | Two apps would mean two logins, two databases, two of everything | Milestone I-1: schema (I-1a), then accounts (I-1b) |
| ☐ | **I6 (revised)** No individual accounts, pairing, FamilyFrame login screens or extra roles (A1 replaces them). Kept: your sessions and CSRF, your admin password, the people list for "for whom", and the original's live sync | Approve | Less to build, port and secure | I-1b becomes much smaller |
| ☐ | **I5** Add `python-dateutil` and `segno` (pure Python) | Approve | Recurrence and QR codes in the reused code | I-1b, I-2 |
| ☐ | **I2** The original's Svelte display and phone app, **built on a workstation**, built files committed; no Node on the Pi. Amends "no SPA, no build step" | Approve | About 6,500 lines of tested UI exist; rewriting them in Jinja would take months | I-3, I-4 |
| ☐ | **I3** The Svelte display goes live only after the Pi benchmark and a 24 h soak ([PI-BENCHMARK.md](PI-BENCHMARK.md)); a failure means fixing the bottleneck, not rewriting | Approve | Only Pi numbers can settle the 1 GB question | I-3 |
| ☐ | **I4** The Svelte phone app replaces your phone pages only after the [parity checklist](INTEGRATION-PLAN.md#10-feature-parity-checklist-before-the-svelte-phone-app-replaces-the-jinja-pages-i4) is complete and the parents have used both for a week | Approve | Your pages stay the fallback until then | I-4, I-5 |
| ☐ | **I7 (small, with I2/I3)** CSP `frame-ancestors 'self'` instead of `'none'`, so the phone app can show a live preview of the frame (same origin only) | Approve | The preview embeds `/display?preview`; no other site can frame the app | Phone preview |
| ☐ | **D4 (optional)** a GitHub Actions workflow that checks the app on Debian Trixie, x86-64 and arm64 (`integration/ci/linux-validation.yml`, staged, inactive) | Your call | No Linux on Zach's workstation; catches dependency, systemd and Caddy problems before the Pi | Linux checks before deploys |

What is already built and tested, and what still needs the Pi: [HARDWARE-READINESS.md](../HARDWARE-READINESS.md).

Dev tooling D1-D3 (dev wrapper, browser tests, reference copies) runs only on workstations. Optional ideas O1-O8 can
wait. Both are listed in [DECISIONS.md](../DECISIONS.md).

## How A1 and A2 work

**A1, Tailscale access** (staged in `integration/access/`, 12 tests):

- **Caddy:** a second site, `household-site.caddy`. It gets its certificate from tailscaled, answers
  Tailscale addresses only (403 otherwise) and stamps `X-Dashboard-Via: tailnet`, exactly like your
  `:8090` admin site.
- **Why not Tailscale Serve:** Serve forwards from 127.0.0.1 with no marker, so the app would take
  every phone for the kiosk. That is finding S1 again.
- **App:** `/login` signs a phone in as the shared "Household" person when the request came through
  that site from a Tailscale address. That is about 10 lines in `login_form`.
  - It is an ordinary session: HttpOnly, Secure, SameSite=Lax and a CSRF token on every change.
  - The LAN site still shows the password form.
  - A forged marker from the LAN or the internet gets nothing.
  - The kiosk is unchanged.
  - `/admin` still asks for your password.
- **Tailnet:** `tailnet-policy.example.hujson`.
  - Parents get the machine shared to them, so they see only `famdash`, port 443.
  - You keep 22 and 8090.
  - Even if the policy were too open, parents have no SSH key and no admin password.
- **Revoking a phone:** unshare the machine, or remove the device, in Tailscale.
- **Your steps after approval** (admin console and Pi, by you):
  - enable HTTPS certificates;
  - share the machine with the parents;
  - set the policy;
  - set `TS_PERMIT_CERT_UID=caddy` and Caddy's `FD_TAILNET`;
  - deploy.
- **iPhones:** turn on Tailscale's "VPN On Demand" so the connection comes back by itself.

**A2, touchscreen Wi-Fi:**

- **Reused from the original:**
  - its hardware layer (`hardware/base.py`, `mock.py`, `pi.py`);
  - `services/network.py` (status, scan, connect with automatic rollback to the previous network,
    retry of saved networks, optional setup hotspot);
  - the Wi-Fi panel and on-screen keyboard;
  - the offline indicator.
- **Only the privilege path changes.** The original's root helper needs sudo and turning off
  `NoNewPrivileges`. Instead, the app calls NetworkManager itself, allowed by a polkit rule for the
  `dashboard` user only. The helper's validation, lock and rollback logic carries over.
- **Who can change what:** the kiosk (`is_local()`) and you can change Wi-Fi; phones only see status.
- **Still to verify on a Pi:** polkit and `nmcli` on Trixie, and how the password is handed over
  without a command line.
- **Offline:** the kiosk loads `127.0.0.1`, so it never depends on the network. Weather and calendar
  keep their last good copy. A small badge says "Offline", "No internet" or "Phones can't connect".
  NetworkManager and tailscaled reconnect on their own.
- **Preview:** in the studio, choose the fixes copy and use Wi-Fi down, Internet out and Tailscale off.
  Open Wi-Fi on the screen and try a wrong password.

## What stays exactly as it is

- **Kept as is:**
  - the Pi setup, desktop kiosk, `kiosk.sh`, watchdog, nightly restart and `/healthz`;
  - Caddy, the local CA (as a fallback until A1 has proven itself) and Tailscale admin;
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
