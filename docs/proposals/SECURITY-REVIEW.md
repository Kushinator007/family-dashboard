# Security review: development tooling and the integration

_2026-12-16 · For Anton · Scope: branch `familyframe-dev` @ the commit that adds this file, compared with `main` @
`df415a5`, plus the original FamilyFrame @ `0700ccc` where it would be integrated. Status: findings and
recommendations. Nothing here enables new network access._

## Summary

- **Production is unchanged.** The branch changes no runtime code on the Pi except two lines that make Anton's own
  tests and admin page portable to Windows (`platform.node()` instead of `os.uname()`), and `db.migrate()` now
  applies each migration and its version bump in one transaction (`4aa686a`). The Windows `gc.collect()`
  workaround in the test fixture was replaced by closing connections explicitly (`8a8393e`).
- **Dev tools are outside production.** They live in a separate ASGI app (`app.dev.server`) that wraps the production
  app. `app.main` neither imports nor mounts them, and a test fails if it ever does.
- **One real issue in the original, to fix before integration (S1).** The original trusts every request from
  127.0.0.1, but behind Caddy every phone arrives from 127.0.0.1. The integration plan (C14) replaces those checks
  with production's `is_local()` and adds spoofing tests.
- **Phones on the LAN:** keep the approved model. That is Caddy HTTPS with the local CA, the app on 127.0.0.1 only,
  logins with CSRF, and admin over Tailscale. The earlier proposal P10 (`0.0.0.0:8000`) is withdrawn.

## 1. Development tooling (this branch)

| # | Item | Finding | Status |
|---|---|---|---|
| D-a | Separation | `app/dev/server.py` imports the production `app` and mounts it under its own routes; production never imports `app.dev`. `uvicorn app.main:app` (the systemd unit) has no `/dev` routes | Tested: `test_production_app_has_no_dev_routes`, `test_production_imports_nothing_from_dev` |
| D-b | Listeners | `scripts/dev.py` runs uvicorn on `127.0.0.1:8000`; the original and fixes copies run on `127.0.0.1:8100` and `8101`. There is no LAN option (P4 is withdrawn) | By construction (`HOST = "127.0.0.1"` constants) |
| D-c | Framing | Production sends `X-Frame-Options: DENY` and `frame-ancestors 'none'`. Only the dev wrapper rewrites these to `SAMEORIGIN`/`'self'` so the studio can show pages in frames. `reference_serve.py` allows framing by `127.0.0.1`/`localhost` origins only | Tested: `test_framing_relaxed_only_in_dev` |
| D-d | Kiosk and admin identity in dev | The wrapper adds `X-Dashboard-Via: tailnet` to `/admin` requests so the admin page renders locally. Reachable only on 127.0.0.1 of the workstation | Tested: `test_admin_page_reviewable_in_dev_only` (200 in dev; production redirects the same request to login) |
| D-e | Dev login bridge | `GET /dev/login/<name>` creates a session without a password, for demo users. It exists only in the wrapper, and `next` must be a relative path (no open redirect) | Tested: `test_demo_login_opens_phone_pages` (incl. `//evil.example`) |
| D-f | Demo credentials | `demo-dev-only` (demo users) and the original's generated demo admin password are documented as throwaway. They exist only in the dev database and the git-ignored `.devdata/` | Not used anywhere in production code |
| D-g | Demo data guard | `check_dev_db()` refuses to seed, reset or change state on any database outside `.devdata/` or the system temp folder. Pointing `DASHBOARD_DB` at a real database raises `NotADevDatabase` | Tested: `test_demo_seed_refuses_non_dev_database` |
| D-h | Personal data | Demo people are invented (Alex, Sam, Robin, Admin). Photos are generated landscapes. The iCal cache holds made-up events. Screenshots in `docs/screenshots/` come only from demo data | Reviewed by hand |
| D-i | Simulated hardware | `app/hardware.py` and the original's `mock` backend never write to the system. Wi-Fi, brightness and power are simulated in memory. The studio "events" call only the reference's `/dev/mock/*` | No root, no `nmcli`, no sysfs writes |
| D-j | Reference bridge | `app/dev/reference.py` forwards studio actions to the original on 127.0.0.1 with the demo admin. It talks to localhost only and fails closed ("not running") | Tested: `test_reference_bridge_reports_not_running` |
| D-k | Original repository | Never written to. The clone and the fixes worktree live under git-ignored `.reference/`; the patch is applied there | Verified `git status` clean in `pi-display-ui` |

**Residual risk:** someone runs `scripts/dev.py` on the Pi. It still binds to 127.0.0.1, and the demo guard keeps
it away from `/var/lib/family-dashboard`. Recommendation: `scripts/deploy.sh` could refuse to start if
`app.dev.server` is the configured app. That check is cheap but optional.

## 2. Integration findings (original → production)

| # | Severity | Finding | Fix in the plan |
|---|---|---|---|
| S1 | **High** if ported unchanged | `client_is_loopback()` treats every 127.0.0.1 client as trusted. That covers the LAN access switch, `request_is_secure()` trusting `X-Forwarded-Proto`, the dev display token and the hotspot middleware. Behind Caddy, every phone is 127.0.0.1 | Replace with production's `is_local()` (127.0.0.1 **and** no `X-Dashboard-Via`). Tests: proxied requests are never kiosk/admin; a client-sent `X-Dashboard-Via` from the LAN can't remove Caddy's (Caddy overwrites it: `header_up X-Dashboard-Via lan`) |
| S2 | Medium | The original binds `0.0.0.0:80` with `CAP_NET_BIND_SERVICE` | Not ported; the unit stays on 127.0.0.1:8000 (C16) |
| S3 | Medium | Root helper via sudoers for Wi-Fi, hotspot, reboot and brightness requires turning off `NoNewPrivileges` | Not ported; optional O2/O3 only, as a narrow systemd path unit or polkit rule, decided separately |
| S4 | Low | CSP `frame-ancestors 'self'` | Production's `'none'` + `DENY` kept (C15) |
| S5 | Low | Two CSRF styles during the transition (form field vs header) | Each route checks its own style; a test per route as required by CLAUDE.md; Jinja forms retire in I-5 |
| S6 | Low | QR pairing codes give phone access to anyone who can see the screen | Codes expire (original: 10 min, single use); only the kiosk (`is_local()`) can create them; admin role can't be paired (admin = Anton via CLI) |
| S7 | Info | Password hash formats differ | No rewrite: hashes stay in production's format; `integration/passwords.verify_any()` accepts both, with strict parameter checks. Tested by logging in after the migration and with hashes made by the original's own code |
| S9 | Low (production) | `auth.verify_password()` raises `ValueError` on a malformed stored hash instead of returning False | Only reachable by a corrupted DB row; `verify_any()` guards it. Worth a one-line fix in production |
| S8 | Info | Two users tables would mean two password sets | One table (I1) |
| S10 | Design (A1) | Household phones are trusted because they are on the tailnet, without a password | Two locks, as for `/admin`: Caddy's Tailscale site answers only 100.64.0.0/10 and fd7a:115c:a1e0::/48 and overwrites `X-Dashboard-Via`; the app also requires the real client address to be a Tailscale address. The tailnet policy limits shared users to port 443; no Funnel, no port forwarding. Tested (`tests/integration/test_household.py`): LAN, internet and unmarked requests get the password form; CSRF still required; `/admin` still needs the admin password; kiosk unchanged; the staged Caddy site parsed by real Caddy |
| S11 | Design (A2) | Wi-Fi changes need privileges | No sudo or root helper (the original's needs `NoNewPrivileges` off): a polkit rule lets user `dashboard` manage NetworkManager connections only. Changes only from the kiosk and the admin; passwords never on a command line. Verify on a spare SD card before adoption |

### Verified results (2026-12-16)

| Check | How | Result |
|---|---|---|
| Real Caddy in front of the production app | `scripts/proxy_check.py`: the repo's Caddyfile, rewritten only to bind 127.0.0.1 on high ports, in front of the app started with the systemd unit's flags on a temp DB | 23/23 pass |
| A phone can't be the kiosk | Same; `/display`, `/admin` and kiosk-only actions through Caddy | Redirect to login |
| Forged `X-Dashboard-Via` / `X-Forwarded-Proto` | Same; Caddy overwrites the header, the app ignores the proto | No bypass |
| CSRF | Same; POST without or with a wrong token | 303 to login, nothing created |
| S1 in the original | `proxy_check.py --s1-demo` and `tests/integration/test_trust.py` run the real original | **Confirmed**: a proxied phone gets the display token. With `integration/trust.py` applied: 403 |
| Pairing expiry, single use, session revocation | The original's own `test_auth` (84/84 tests pass at `0700ccc`) | Pass; ported unchanged with I-1b |
| Cookie isolation (three localhost instances) | `reference_serve.py` renames cookies per port; `test_reference_instances_keep_their_cookies_apart` | Pass |
| Dev code out of production | `test_production_app_has_no_dev_routes`, `test_production_imports_nothing_from_dev` | Pass |

Caddy was tested with the official Windows binary (v2.11.9, SHA-512 checked, kept in git-ignored `.devtools/`).
Nothing listened beyond 127.0.0.1 and no network setting was changed.

## 3. Parents' phones on the home network: recommendations

The current approved setup is already the minimum-exposure option. Keep it.

1. **HTTPS on the LAN through Caddy and its local CA** (approved). Session cookies stay `Secure`, `HttpOnly` and
   `SameSite=Lax`. The Svelte PWA's service worker needs HTTPS, which this already provides.
2. **The app listens on 127.0.0.1 only** (approved). Caddy is the only LAN listener (443, plus 80 to redirect). No
   `0.0.0.0` listener. P10 is withdrawn.
3. **Local accounts.** Parents log in with a password, or pair once by QR code from the kiosk after I1. Login
   throttling stays. Sessions can be revoked from the admin page (I1) or the CLI.
4. **Admin over Tailscale only** (approved): the `:8090` admin site and SSH. Nothing privileged is reachable from
   the LAN.
5. **No port forwarding, no public tunnel, no UPnP.** Parents away from home don't need access today. If that
   changes, Tailscale on their phones (O6) is preferred over any public exposure.
6. **mDNS name** `famdash.local` (approved). If a router breaks mDNS, use a DHCP reservation and give the IP address
   in Caddy's certificate.
7. **Firewall (optional, cheap):** `nftables` allowing 22 and 8090 on `tailscale0` only, and 80/443 on the LAN.
   Today Caddy and sshd are the only listeners, so this is defence in depth, not a fix.
