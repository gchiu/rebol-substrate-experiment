# Glon Worlds W5.7.3 test reference

This directory contains the small, read-only reference inputs that the
Glon Worlds test suites need from the historical W5.7.3 K3 worktree:

- `scripts/w5.7-migrate.py` — Phase A groups/membership/media schema;
- `scripts/w5.7e-messages.py` — messages.ndjson -> SQLite migration;
- `scripts/w5.7.3-invites.py` — invitation migration helper;
- `deploy/glon-worlds/pwa/` — the W5.7.3 PWA shell, CSS, worker, manifest and
  icons used by the PWA/UI assertions;
- `deploy/glon-worlds/Caddyfile.worlds` — the reference Caddyfile.

They are copied from the project-owned K3 worktree so a clean clone does not
depend on an external K3 worktree or any developer machine. They are test fixtures only and contain no production data,
credentials or secrets. Set `GLON_K3_ROOT` to use a different external K3
tree when auditing a historical deployment.
