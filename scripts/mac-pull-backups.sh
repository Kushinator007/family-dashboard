#!/bin/bash
# Run ON THE MAC. Copies the Pi's nightly backups into ~/FamilyDashboardBackups.
# Uses the `famdash` SSH alias (Tailscale), so it works from anywhere.
set -euo pipefail
DEST="$HOME/FamilyDashboardBackups"
mkdir -p "$DEST"
chmod 700 "$DEST"
# config-*.tar.gz holds secrets and Caddy's CA key in plain form: it stays on the Pi. Off the Pi, configuration
# travels only inside the encrypted offsite-*.tar.gpg bundles (scripts/backup.sh step 4).
rsync -a --timeout=60 --exclude 'config-*' --exclude '*.part' --exclude 'predeploy/' famdash:/var/backups/family-dashboard/ "$DEST/"
rm -f "$DEST"/config-*.tar.gz
echo "$(date '+%Y-%m-%d %H:%M') pulled $(ls "$DEST" | wc -l | tr -d ' ') files into $DEST"
