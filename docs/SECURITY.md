# Security

## Threat model (short)
A household device holding family reminders and calendars, later possibly health data. Main risks: exposure to the
internet, someone on the LAN changing data or settings, leaked calendar URLs or tokens, and loss of data.

## Rules
- **No public exposure.** No router port-forwards, no Tailscale Funnel. Admin access only via Tailscale.
- **App binds to 127.0.0.1.** LAN access for parents (M2) will be added deliberately with login, CSRF protection and secure cookies.
- **Roles:** `family` (parents: reminders, events, wallpaper) and `admin` (Anton: everything). Admin routes only over Tailscale.
- **SSH:** key-only (`id_ed25519_new` from the admin Mac). Password login stays off.
  Cleanup to verify: `/etc/ssh/ssh_config.d/99-temp.conf` (stray client-side file from setup, harmless) — remove with `sudo rm`.
- **Secrets** live in `/etc/family-dashboard/secrets.env` (root, mode 600), loaded by systemd. Never in Git. Template: `secrets.env.example`.
- **Google calendars** are read through secret iCal URLs (read-only). Treat each URL as a password; reset it in Google Calendar settings if leaked.
- **Uploads (M2+):** size cap, decode and re-encode images with Pillow, strip EXIF/GPS, random filenames.
- **Service sandboxing:** the app runs as the unprivileged `dashboard` user with systemd hardening (`ProtectSystem=strict`, `ProtectHome`, `NoNewPrivileges`).
- **Data in Git:** never databases, photos, family names, calendar URLs, tokens or health data.
- **Health data (Phase 4):** per-user tables, explicit opt-in per metric, shown on the shared screen only with that person's consent.
