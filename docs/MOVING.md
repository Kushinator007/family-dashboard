# Moving the dashboard to Mom and Dad's home

Every command is labelled **Mac** or **Pi**. Pi commands are single lines; run them one at a time.

## Before you leave (at your place)
1. **Pi:** `/opt/family-dashboard/scripts/health.sh` — everything should say OK.
2. **Pi:** `sudo /opt/family-dashboard/scripts/backup.sh` — fresh backup.
3. **Mac:** pull it: `rsync -a famdash:/var/backups/family-dashboard/ ~/FamilyDashboardBackups/`
4. **Tailscale admin page** (login.tailscale.com/admin/machines): on **famdash**, ⋯ → **Disable key expiry**. Otherwise remote access stops after ~6 months.
5. **Pi:** add their Wi-Fi now if you know the name and password (it's saved next to yours, and the Pi picks whichever is in range):
   `sudo nmtui` → *Edit a connection* → *Add* → *Wi-Fi*, type their Wi-Fi name (SSID) and password, *OK*, *Back*, *Quit*.
6. **Pi:** if they're in a different time zone: `sudo timedatectl set-timezone America/Chicago` (example; list with `timedatectl list-timezones`).
7. `sudo shutdown -h now`, then unplug.

## At their home
1. Plug in the **monitor adapter first**, then HDMI and touch, then the Pi's power last.
2. Wait for the clock (under ~2 min). If it shows the desktop with no Wi-Fi, use a USB keyboard + `sudo nmtui` on the Pi.
3. **Mac (from anywhere):** `ssh famdash` then `/opt/family-dashboard/scripts/health.sh` — check the Wi-Fi name and time.
4. **Each parent's iPhone, on their Wi-Fi:** follow `docs/IPHONE_SETUP.md` (install the certificate profile, trust it, log in, add to Home Screen).
5. Add a test reminder from each phone and tick it off on the screen.
6. Check the time on the screen is right.

## If something goes wrong
- Clock never appears: see Troubleshooting in `docs/DEPLOYMENT.md`.
- `famdash.local` doesn't load on their iPhones: some routers block `.local` names. Find the Pi's IP in their router's device list (or `hostname -I` on the Pi) and tell me; we'll add it to Caddy.
- Lost data: restore from a backup (`docs/DEPLOYMENT.md`, Restore).
