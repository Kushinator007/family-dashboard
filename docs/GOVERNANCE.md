# Governance

Recorded 2026-12-20 at Zach's direction (Zach owns the famdash Raspberry Pi).

## Who decides what

| Scope | Who approves | How it is recorded |
|---|---|---|
| The famdash Pi: architecture, features, security changes, configuration, deployments | **Zach** (device owner) | `docs/DECISIONS.md` row "Approved (Zach, device owner, DATE)" |
| The shared `main` branch of this repository | **Anton** reviews and merges PRs (unchanged) | PR review; DECISIONS row "Approved (Anton, DATE)" |
| Anton's own devices and his Tailscale network | Anton | |

Anton remains a collaborator: he keeps his admin and SSH access to the Pi, and changes that are meant for
`main` still go through his review. His approval is not needed before a change is deployed to the famdash Pi.
Decisions Anton approved before 2026-12-20 stay recorded as his; new ones name the person who actually
approved them.

## Branches

- `famdash-live`: what runs on the famdash Pi. Zach approves what lands here; it is deployed with
  `scripts/deploy.sh` (the Pi's `/etc/family-dashboard/deploy.env` sets `FD_DEPLOY_REF=origin/famdash-live`,
  so a plain `deploy.sh` never moves the Pi back to `main` by accident).
- Feature branches (`ff-*`): work in progress; merged into `famdash-live` when tests pass.
- `main`: shared. Offer `famdash-live` work to `main` by PR when it is useful to Anton; this file and the
  CLAUDE.md approval lines are about `famdash-live` and need Anton's agreement before they land on `main`.
- If Zach wants the deployment branch fully under his own control, fork the repository to his GitHub account
  and point the Pi's `origin` at the fork (Pi: `cd /opt/family-dashboard && git remote set-url origin <fork URL>`).
  Nothing else changes.

## Rules that stay in force everywhere

No personal data or secrets in Git (the repository is public); the app binds to 127.0.0.1; every state-changing
phone route checks CSRF; no public exposure (no port forwarding, no Funnel); the app never runs as root;
household access never grants SSH or OS access; deployments back up first and roll back on failure.
