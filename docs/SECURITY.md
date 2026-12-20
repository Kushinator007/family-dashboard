# Security

## Threat model (short)
A household device holding family reminders and calendars, later possibly health data. Main risks: exposure to the
internet, someone on the LAN changing data or settings, leaked calendar URLs or tokens, and loss of data.

## Rules
- **No public exposure.** No router port-forwards, no Tailscale Funnel. Admin access only via Tailscale.
- **App binds to 127.0.0.1.** Phones reach it only through Caddy on the LAN (HTTPS, local CA trusted per phone, see `docs/IPHONE_SETUP.md`). Port 80 serves only the CA certificate and redirects.
- **Household access (proposal A3):** phones on Tailscale's household site are signed in automatically as the shared, disabled "Household" person (A1; trusted only for Caddy's household marker plus a Tailscale source address, never 100.115.92.0/23, and never for anything arriving through the LAN site). On the home Wi-Fi, once a household password is set, `https://famdash.local` asks only for that password (min 10 characters, scrypt) and gives the same Household session; 5 failures per phone address and 30 for all phones together per 15 min. Revoke all household phones from `/admin` or `manage household-sign-out-all`; changing the password does the same. A household session is never an admin and grants nothing outside the app.
- **Logins:** one account per person (`python -m app.manage`), scrypt-hashed passwords, 1-year sessions (random token, only its SHA-256 stored), cookie `HttpOnly; SameSite=Lax; Secure`. 5 failed logins per client per 15 min, then blocked.
- **CSRF:** every phone POST carries the session's CSRF token. Kiosk routes accept only localhost requests without the Caddy header and reject foreign `Origin`s.
- **Headers:** CSP `default-src 'self'`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`. Templates auto-escape.
- **Audit log:** creates, edits, toggles, deletes and logins are recorded in `audit_log`.
- **Accepted risk:** anyone on the home Wi-Fi can reach the login page; with A3 they can also use up the household-password limit and lock the home-Wi-Fi sign-in for 15 minutes (Tailscale phones and signed-in phones are unaffected). The kiosk screen itself needs no login (it's in the house).
- **Roles:** `family` (parents: reminders, events, wallpaper) and `admin` (Anton: everything). The admin page (`/admin`) works only through Caddy's port-8090 site, which answers only Tailscale addresses (100.64.0.0/10) and marks requests with `X-Dashboard-Via: tailnet`; the app also requires an admin login. The service user is in `systemd-journal` (read logs) and `video` (vcgencmd) for this page; it has no sudo.
- **SSH:** key-only (`id_ed25519_new` from the admin Mac). Password login stays off.
  Cleanup to verify: `/etc/ssh/ssh_config.d/99-temp.conf` (stray client-side file from setup, harmless) — remove with `sudo rm`.
- **Secrets** live in `/etc/family-dashboard/secrets.env` (root, mode 600), loaded by systemd. Never in Git. Template: `secrets.env.example`.
- **Google calendars** are read through secret iCal URLs (read-only), stored only in `/etc/family-dashboard/secrets.env` (root, 600) and passed to the sync job by systemd. The sync never logs or stores the URL. Treat each URL as a password; reset it in Google Calendar settings if leaked.
- **Photo uploads (M6):** logged-in users only, CSRF-checked, 25 MB and 30 files per upload, 300 photos max, decompression-bomb limit. Pillow decodes and re-encodes every photo to a 1280x800 JPEG, which drops EXIF/GPS location and anything hidden in the file. Stored under random 24-hex names; the server only serves names of exactly that shape (no path tricks). Photos are viewable only by the kiosk or a logged-in phone.
- **Service sandboxing:** the app runs as the unprivileged `dashboard` user with systemd hardening (`ProtectSystem=strict`, `ProtectHome`, `NoNewPrivileges`).
- **Backups** contain the database, wallpaper photos, `secrets.env` (Google calendar URLs) and Caddy's CA private key. On the Pi they're root:adm, mode 750; on the Mac `~/FamilyDashboardBackups` is mode 700. Treat the Mac folder like a password store (FileVault on).
- **Outbound calls:** Google iCal (if set) and Open-Meteo weather (town coordinates only). Nothing else leaves the house.
- **Data in Git:** never databases, photos, family names, calendar URLs, tokens or health data.
- **Health data (Phase 4):** per-user tables, explicit opt-in per metric, shown on the shared screen only with that person's consent.
