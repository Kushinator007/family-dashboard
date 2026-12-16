# integration/ (staged, not used by the running app)

This folder holds FamilyFrame integration work that is waiting for Anton's approval (decision I1 in
`docs/DECISIONS.md`). `app/` doesn't import anything from here, and nothing here runs on the Pi.

| File | What it is | Moves to, after approval |
|---|---|---|
| `migrations/009-013_*.sql` | Additive schema for the original's features: new tables and new columns only, no rebuilds, no rewrites of existing values | `app/migrations/` (milestone I-1a) |
| `passwords.py` | `verify_any()` accepts production's and the original's scrypt hashes, so no password is rewritten | `app/auth.py` (I-1b) |
| `trust.py` | Fix for S1: the original's loopback checks replaced by production's `is_local()` / `via_https()` rules | The ported original backend (I-1b) |
| `rehearsal.py` | Builds a synthetic v8 database, migrates a copy, and compares every value before and after | Stays a dev tool |

Run (on the workstation, not the Pi):

- Tests: `python -m pytest tests/integration`
- Rehearsal on synthetic data: `python -m integration.rehearsal`
- Rehearsal on a copy of a backup, if Anton provides one: `python -m integration.rehearsal --backup <file>`. The source is opened read-only,
  and the script refuses any path under `/var/lib/family-dashboard/`.
