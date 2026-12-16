#!/bin/bash
# Run ON THE MAC. Copies the Pi's nightly backups into ~/FamilyDashboardBackups.
# Uses the `famdash` SSH alias (Tailscale), so it works from anywhere.
set -euo pipefail
DEST="$HOME/FamilyDashboardBackups"
mkdir -p "$DEST"
chmod 700 "$DEST"
rsync -a --timeout=60 famdash:/var/backups/family-dashboard/ "$DEST/"
echo "$(date '+%Y-%m-%d %H:%M') pulled $(ls "$DEST" | wc -l | tr -d ' ') files into $DEST"
