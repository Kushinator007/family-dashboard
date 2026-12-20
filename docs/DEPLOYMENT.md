# Deployment

Every command is labelled **Mac** or **Pi**. Pi commands are single lines and run at an `anton@famdash` prompt
(the Pi's own terminal, or `ssh famdash` from the Mac).

## 1. Fresh Pi (done 2026-12-15)
1. **Mac:** Raspberry Pi Imager → Raspberry Pi OS (64-bit) desktop → microSD. Customisation: hostname `famdash`, user `anton`,
   Wi-Fi (country US), SSH with public key `~/.ssh/id_ed25519_new.pub`.
2. Wire with power OFF: HDMI, touch USB, **monitor on its own 5V/3A adapter**, Pi power last.
3. First boot takes ~5 min and may reboot once. **Do not cut power during first boot** (it breaks the root partition ID; fix = re-flash).

## 2. Remote access (done)
- **Pi:** `curl -fsSL https://tailscale.com/install.sh | sh` then `sudo tailscale up`
- **Pi:** `sudo tailscale set --ssh=false` (we use OpenSSH keys, not Tailscale SSH)
- Tailscale admin console → famdash → **Disable key expiry**.
- **Mac** `~/.ssh/config`:
  ```
  Host famdash
    HostName famdash.<tailnet>.ts.net
    User anton
    IdentityFile ~/.ssh/id_ed25519_new
    IdentitiesOnly yes
    AddKeysToAgent yes
    UseKeychain yes
  ```

## 3. Give the Pi read access to the repo
1. **Pi:** `ssh-keygen -t ed25519 -N "" -f ~/.ssh/github_deploy -C famdash-deploy`
2. **Pi:** `cat ~/.ssh/github_deploy.pub` → GitHub repo → Settings → Deploy keys → Add (read-only).
3. **Pi:** `printf 'Host github.com\n  IdentityFile ~/.ssh/github_deploy\n' >> ~/.ssh/config`

## 4. Install the app and kiosk (Milestone 1)
1. **Pi:** `sudo install -d -o anton -g anton /opt/family-dashboard`
2. **Pi:** `git clone git@github.com:Kushinator007/family-dashboard.git /opt/family-dashboard` (answer `yes` to github.com's fingerprint)
3. **Pi:** `cd /opt/family-dashboard && sudo scripts/pi-setup.sh`
4. **Pi:** `sudo reboot`

The setup script installs packages, creates the `dashboard` service user and `/var/lib/family-dashboard`,
builds `.venv`, installs `family-dashboard.service` (127.0.0.1:8000), installs Caddy with `deploy/caddy/Caddyfile`, writes the labwc autostart that runs
`deploy/kiosk/kiosk.sh`, enables desktop auto-login and disables screen blanking.

## 5. Google calendars (M3, optional)
1. In Google Calendar on a computer: Settings → pick the calendar → Integrate calendar → copy **Secret address in iCal format**.
2. **Pi:** `sudo nano /etc/family-dashboard/secrets.env` and add, e.g. `GOOGLE_ICAL_URL_1=<paste>` and `GOOGLE_ICAL_LABEL_1=Mom` (use `_2` for a second calendar). Save with Ctrl+O, Enter, Ctrl+X.
3. **Pi:** `sudo systemctl start family-dashboard-calsync` then `journalctl -u family-dashboard-calsync -n 5` (should say `ok`).
Never paste these URLs into chat, issues or Git.

## 5b. Accounts (M2)
- **Pi:** `cd /opt/family-dashboard && sudo -u dashboard .venv/bin/python -m app.manage add-user Mom` (prompts for a password)
- Also: `list-users`, `set-password NAME` (logs that person's phones out), `remove-user NAME`.
- Phones: follow `docs/IPHONE_SETUP.md`.

## 6. Update (safe, with automatic rollback)
- **Pi:** `/opt/family-dashboard/scripts/deploy.sh` (as any admin in the `sudo` group: the checkout is group-owned by `sudo` with `core.sharedRepository=group`, set by `pi-setup.sh`; if the SSH remote needs a key the admin doesn't have, it fetches the public repo over HTTPS)
- It backs up first, checks out the newest deployment branch (`FD_DEPLOY_REF` in `/etc/family-dashboard/deploy.env`; on the famdash Pi `origin/famdash-live`, see `docs/GOVERNANCE.md`; without that file `origin/main`), applies only what changed, checks health, and restarts the kiosk. If the app is unhealthy it switches back to the previous version by itself.
  - App code, templates or docs changed: restarts the app (database migrations run on start). A few seconds.
  - `requirements.txt` changed: reinstalls the Python packages, then restarts the app.
  - `scripts/pi-setup.sh` or `deploy/systemd`, `deploy/caddy` changed: runs the full setup.
  - Even the full setup skips `apt-get` when every package is already installed, and leaves the journal settings alone when they haven't changed.
- Force the full setup: `/opt/family-dashboard/scripts/deploy.sh --full` (also works when already up to date).
- No reboot is needed after a deploy.
- The screen always loads the new CSS/JS after a deploy: pages link `/static/...?v=<file time>` and static files are sent with `Cache-Control: no-cache` (before this, the kiosk could keep showing old styles and scripts for hours).
- Deploy a specific commit: `/opt/family-dashboard/scripts/deploy.sh <commit>`. The checkout is "detached"; that's expected.
- Health report any time: `/opt/family-dashboard/scripts/health.sh`

## 6b. Admin status page
- On any device signed in to your Tailscale: open `http://famdash.<your-tailnet>.ts.net:8090/admin` (full Tailscale name; the short `famdash` often doesn't resolve in browsers) and log in as **Anton**.
- Shows services, screen check-in, power, temperature, memory, disk, last backup, calendar/weather sync, Wi-Fi, logs and recent activity. Buttons restart the screen's browser or the app.

### Giving Zach admin access
1. **Pi:** `cd /opt/family-dashboard` then `sudo -u dashboard .venv/bin/python -m app.manage set-role Zach admin`
2. **Tailscale admin console** (login.tailscale.com/admin/machines): on **famdash**, ⋯ → **Share…** and send the invite to Zach (he signs in with his own Tailscale account). He then opens `http://<Pi Tailscale IP>:8090/admin` (the IP shown for famdash in his Tailscale app).

## 7. Backups
- **Pi:** a timer runs `scripts/backup.sh` daily at 03:30. It keeps 14 days in `/var/backups/family-dashboard/` (root:adm, 750): the database (checked with `integrity_check`), a mirror of the photos (`photos/`, `thumbs/`), a tar of `/etc/family-dashboard` + Caddy's certificate authority (plain, **stays on the Pi**), and, when admin keys are set up, `offsite-DATE.tar.gpg`: database, config, photos and the system identity (SSH host keys, saved Wi-Fi, Tailscale node state, admin SSH keys, sudo rules, kiosk session), encrypted to the admins' public keys. The Pi holds no private key. `LAST_SUCCESS` holds the time of the last complete backup.
- **Admin backup key (once per admin, on their own computer):** `gpg --quick-gen-key "FamilyFrame backups (NAME)" ed25519 cert never` then `gpg --quick-add-key FINGERPRINT cv25519 encr never`, pick a strong passphrase, and keep an offline copy of `gpg --export-secret-keys --armor FINGERPRINT` (paper/USB in a safe place). Send the public key (`gpg --armor --export FINGERPRINT`) to the Pi and append it to `/etc/family-dashboard/backup-recipients.asc` (root, 644). Several admins = several keys in that file; each can decrypt alone.
- **Off the Pi (any admin computer: Windows Git Bash, Mac, Linux):** `scripts/pull-backups.sh [host] [dest]` copies the encrypted bundles, database copies and photo mirror into `~/FamilyFrameBackups`, keeps 90 days in `archive/`, checks every database and bundle, and never copies the plain config archives. Missed days are caught up from the Pi's 14 days. Anton's Mac job (`mac-pull-backups.sh`) also skips the plain config archives.
- Backup now: `sudo /opt/family-dashboard/scripts/backup.sh`
- **Mac, one-time setup** (pulls daily at 10:00 into `~/FamilyDashboardBackups`, needs no repo clone):
  1. Save `deploy/mac/com.familydashboard.pullbackups.plist` from GitHub to `~/Library/LaunchAgents/`.
  2. `ssh-add --apple-use-keychain ~/.ssh/id_ed25519_new` (so the job can use the key without asking).
  3. `launchctl load ~/Library/LaunchAgents/com.familydashboard.pullbackups.plist`
  4. Test now: `launchctl start com.familydashboard.pullbackups` then `cat /tmp/familydashboard-pull.log` and `ls ~/FamilyDashboardBackups`.

### Restore (Pi)
1. `ls /var/backups/family-dashboard/` and pick a `dashboard-YYYY-MM-DD....db`.
2. `sudo systemctl stop family-dashboard`
3. `sudo cp /var/backups/family-dashboard/dashboard-CHOSEN.db /var/lib/family-dashboard/dashboard.db`
4. `sudo chown dashboard:dashboard /var/lib/family-dashboard/dashboard.db`
5. `sudo rm -f /var/lib/family-dashboard/dashboard.db-wal /var/lib/family-dashboard/dashboard.db-shm`
6. Photos (optional): `sudo cp -a --no-clobber /var/backups/family-dashboard/photos /var/backups/family-dashboard/thumbs /var/lib/family-dashboard/` then `sudo chown -R dashboard:dashboard /var/lib/family-dashboard`
7. `sudo systemctl start family-dashboard`
On a freshly flashed card: install as in sections 3-4, copy the backup files over from the Mac with `scp`, restore the database as above, and unpack the config tar with `sudo tar -xzf config-CHOSEN.tar.gz -C /`. Restoring Caddy's CA means phones don't need to re-trust the certificate.

### Rebuild onto a replacement SD card (whole system)
Database-only restore (above) and a whole-system rebuild are different things; this is the second.
1. **Admin computer:** decrypt the newest bundle: `gpg -d offsite-DATE.tar.gpg | tar -x -C restore/` (gives
   `dashboard-DATE.db`, `config-DATE.tar.gz`, `system-DATE.tar.gz`, `photos/`, `thumbs/`). Keep `restore/` private; delete it after.
2. **Retire the old card first.** Power the old Pi off (or keep its card out) before step 5. Restoring the system identity
   while the old card still runs puts two machines with the same SSH host key and the same Tailscale node on the network.
3. Flash Raspberry Pi OS (64-bit, Trixie, desktop), hostname `famdash`, user `anton`, connect Wi-Fi, enable SSH (Imager settings).
4. **Pi:** clone the repo to `/opt/family-dashboard` (section 3) and run `cd /opt/family-dashboard && sudo scripts/pi-setup.sh`.
5. **Pi (identity, only after step 2):** copy `system-DATE.tar.gz` over, then one line at a time:
   - `sudo systemctl stop tailscaled`
   - `sudo tar -xzf system-DATE.tar.gz -C / && sudo chmod 600 /etc/NetworkManager/system-connections/*`
   - `sudo systemctl restart ssh NetworkManager tailscaled` (same host key, saved Wi-Fi and Tailscale node as before; nobody re-pairs)
6. **Pi (data and config):** `sudo tar -xzf config-DATE.tar.gz -C /` (secrets, kiosk flags, Caddy CA: phones keep trusting it),
   then the database and photos as in Restore (Pi) steps 2-7.
7. `sudo scripts/pi-setup.sh` again, `sudo reboot`, then `scripts/health.sh` and `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`
   (must match the fingerprint admins already trust).

**Test restores** go onto a workstation (the app runs against the restored database, as in `docs/DEVELOPMENT.md`) or a spare Pi
**without step 5**: never give a test device the live Pi's host keys, Wi-Fi profiles or Tailscale state. A spare Pi that should
join Tailscale for a test uses its own `tailscale up` login and a different hostname, and is removed from the tailnet afterwards.

## Troubleshooting
| Symptom | Check (Pi) |
|---|---|
| White screen | Kiosk watchdog restarts Chromium within ~2 min. Check `journalctl -t kiosk -n 20`, `journalctl -t chromium -b -n 50` and `curl -s 127.0.0.1:8000/healthz` (`seconds_since_display_ping`) |
| Blank/desktop instead of clock | `systemctl status family-dashboard` and `curl -s 127.0.0.1:8000/healthz` |
| App errors | `journalctl -u family-dashboard -n 50` |
| Power problems | `vcgencmd get_throttled` (want `throttled=0x0`) |
| Leave kiosk to use the desktop | plug in a keyboard, Alt+F4 closes Chromium (it relaunches in 3 s); `ssh famdash` and `mv ~/.config/labwc/autostart ~/autostart.off` then reboot to disable |
| Boot drops to `(initramfs)` | first boot was interrupted; re-flash the card |

## Move the Pi to Zach's tailnet (Tailscale ownership)

Goal: Zach administers the tailnet (devices, sharing, HTTPS, policy); Anton keeps development access through a
machine share; parents get the household site only; Zach's other devices stay unreachable from the Pi and from
anyone the Pi is shared with. Sharing one machine never exposes the rest of the tailnet to the people it is shared with.

**Before:** LAN SSH works without Tailscale (`ssh famdash`, the recovery path); a fresh backup is pulled
(`scripts/pull-backups.sh`); Anton knows the time. Nothing below touches Wi-Fi or the LAN site.

1. **Zach's admin console → Access controls.** The default policy lets every device reach every other; replace it
   with (keep any rules you already rely on, and use **Preview rules** to check each person):
   ```
   "tagOwners": { "tag:famdash": ["autogroup:admin"] },
   "acls": [
     { "action": "accept", "src": ["autogroup:member"], "dst": ["*:*"] },            // your own devices, as today
     { "action": "accept", "src": ["ANTON_LOGIN"], "dst": ["tag:famdash:22,443,8090"] },
     { "action": "accept", "src": ["PARENT1_LOGIN", "PARENT2_LOGIN"], "dst": ["tag:famdash:443"] }
   ]
   ```
   The Pi is tagged, so no rule lets it start connections to anything (it doesn't need to).
   Every device of yours (rule 1) can open the household site and is signed in automatically. To keep one of
   your own devices (an always-on assistant box, say) out, tag that device too and give it only the rules it needs.
2. **DNS:** MagicDNS on, **Enable HTTPS**. Note the tailnet name (`tailXXXX`, the part before `.ts.net`).
3. **Nothing to copy:** the Pi logs in interactively and asks for the tag itself, so no auth key passes through
   chat or shell history, and the Pi is never an untagged member device (which the first rule would let reach
   everything). Optional alternative: Settings → Keys → auth key (one-off, tagged `tag:famdash`, 1 hour).
4. **Pi, over LAN SSH** (adds a second login and switches to it; the old one stays as a fallback). From the admin computer:
   - `ssh -t famdash "sudo tailscale login --hostname=famdash --advertise-tags=tag:famdash"` and open the printed
     `https://login.tailscale.com/a/...` link, signed in as the tailnet admin; approve. (Tailscale SSH to the Pi drops
     here; LAN SSH stays.)
   - `tailscale status` (new 100.x address, `famdash.tailXXXX.ts.net`)
   - If anything is wrong: `sudo tailscale switch --list` then `sudo tailscale switch <old profile>`.
5. **Household site and HTTPS, Pi:** `echo 'FD_TAILNET=tailXXXX' | sudo tee /etc/family-dashboard/tailnet.env` then
   `/opt/family-dashboard/scripts/deploy.sh --full HEAD` (`HEAD` = stay on the deployed commit; writes the Caddy site, lets Caddy fetch the `ts.net` certificate,
   restarts tailscaled once). Check: `https://famdash.tailXXXX.ts.net` from a phone on Tailscale.
6. **Share:** console → Machines → famdash → **Share…** to Anton and each parent (they accept with their own free
   Tailscale accounts). Shared machines keep the owner's name, so everyone uses `famdash.tailXXXX.ts.net`.
7. **Update clients:** `famdash-ts` SSH alias → `famdash.tailXXXX.ts.net`; Anton's `famdash` alias and Mac backup job
   (they used his tailnet name); `/admin` is now `http://famdash.tailXXXX.ts.net:8090/admin`.
8. **Retire the old identity:** Anton removes famdash from **his** console (Machines → famdash → Remove); then on the Pi
   `sudo tailscale switch --list` then `sudo tailscale switch remove <old ID>`.
   One device, one tailnet identity.
9. `sudo /opt/family-dashboard/scripts/backup.sh` and pull it: bundles from before step 4 hold the **old** Tailscale
   identity; when restoring one of those, skip `var/lib/tailscale` and log in again instead.

## Household access over Tailscale (decision A1, v0.14)

Phones on Tailscale open `https://famdash.<tailnet>.ts.net` and are signed in automatically as the shared
"Household" person (no password; normal session + CSRF). The home-Wi-Fi site and its CA stay as a fallback.
`/admin` still needs the admin password and stays on `:8090`.

One-time setup (whoever administers the tailnet; for the move to Zach's tailnet use the section above):
1. Tailscale admin console → **DNS**: MagicDNS on, then **Enable HTTPS** (certificates for `*.ts.net`).
2. Admin console → Machines → `famdash` → **Share…**, invite each parent's Tailscale account (they install the
   Tailscale app on their iPhones and accept). Sharing gives them only this machine.
3. On the Pi, one line at a time (`tailXXXX` is the part of the machine name before `.ts.net`):
   - `echo 'FD_TAILNET=tailXXXX' | sudo tee /etc/family-dashboard/tailnet.env`
   - `/opt/family-dashboard/scripts/deploy.sh`
4. On each iPhone: Tailscale app → Settings → **VPN On Demand** on, then open the address in Safari and
   Add to Home Screen.

Revoke a phone: remove the share or the device in the Tailscale admin console.

### Household password for the home Wi-Fi (A3, approved by Zach 2026-12-20, live)

Off until a password is set; until then `https://famdash.local` keeps the per-person form.
- Set or change it (Pi): `cd /opt/family-dashboard && sudo -u dashboard .venv/bin/python -m app.manage household-password`
  From an admin computer in one go (the password is typed on the Pi's prompt, never on a command line):
  `ssh -t famdash "cd /opt/family-dashboard && sudo -u dashboard .venv/bin/python -m app.manage household-password"`
- Sign out every household phone (Pi): `cd /opt/family-dashboard && sudo -u dashboard .venv/bin/python -m app.manage household-sign-out-all`, or the button on `/admin`.
- Changing the password signs every household phone out (Tailscale phones sign back in on their own).
- Turn it off again (Pi): `cd /opt/family-dashboard && sudo -u dashboard .venv/bin/python -m app.manage household-password-off` (also signs household phones out; Tailscale phones sign back in on their own).
Optional tighter policy: `integration/access/tailnet-policy.example.hujson` (parents: port 443 only).
