# Persistent storage migration plan (not executed; needs Graham's approval)

## Problem
The live classroom runs entirely from `/var/tmp`:
`/var/tmp/glon-card-accounts-stage` (app, web files, database, Caddy config
and local CA, deployment backups) and `/var/tmp/glon-srs9-runtime` (glon-o2,
web.glon, glon-lib). `/usr/lib/tmpfiles.d/tmp.conf` contains
`q /var/tmp 1777 root root 30d`, and `systemd-tmpfiles-clean.timer` runs daily:
any file whose access, modification and change times are all older than 30
days can be deleted. Files read every day (served pages, the database) stay
fresh; files read only at service start (runtime, `web.glon`, `glon-lib`,
`app9457.glon`) or rarely (seldom-used lesson audio, recovery backups) age
out. Measured exposure on 2026-12-23: first live files eligible about
**16–18 January 2027**, i.e. during the first teaching weeks. A deletion would
not stop the running service, but the next restart would fail, and recovery
files could disappear. The Seyip, vocabulary and Mandarin previews in
`/var/tmp` are exposed in the same way.

## Step 1 — immediate protection (sudo, one file; reversible)
```
sudo tee /etc/tmpfiles.d/glon-languages.conf >/dev/null <<'EOF'
# Glon Languages: never age-clean these (GL-LANG-OPS-JAN27)
x /var/tmp/glon-*
x /var/tmp/pyvenv
x /var/tmp/acct-r4-browser-libs
x /var/tmp/pw
EOF
sudo systemd-tmpfiles --cat-config | grep -n 'glon-' | head    # check it is loaded
```
Removal later: `sudo rm /etc/tmpfiles.d/glon-languages.conf`.
This alone removes the January risk for every Glon directory.

## Step 2 — move the classroom to `/home/graham/glon-languages-prod`
Tool: `storage/migrate_storage.sh plan|migrate|rollback storage/production.conf`.

| Item | Old | New | How |
|---|---|---|---|
| runtime | /var/tmp/glon-srs9-runtime | runtime/ | copy |
| app, LAST-*, deploy records | stage/ | ./ | copy |
| TLS for the app | ~/repos/glon-acct-r/tests/https-g1/.cert | tls/ (0700) | copy |
| Caddy config, local CA | stage/Caddyfile, caddy-data | ./Caddyfile, caddy-data | copy, paths rewritten, validated |
| web files (381 MB) | stage/web | web/ | hard links (no extra space) |
| deployment backups (2.1 GB) | stage/backups | backups/ | hard links |
| database | stage/private-card-accounts | private-card-accounts/ (0700) | SQLite backup API, app stopped |
| logs | stage/*.log | logs/ | new files |

Unit files (`glon-accounts-staging.service`, `glon-accounts-caddy.service`)
are rewritten by path substitution and the old ones kept in `migration/`. The
root Caddy and its learn.tungjung.nz block are **unchanged** (ports stay 9456/9455).
Extra disk: about 30 MB (database, runtime, config). Hard links share data with
the old copies; the `/var/tmp` names can be retired later (separate approval).

Downtime: the app is stopped only while the database is copied and the units
restarted. Rehearsed (tests/storage_rehearsal.sh, production-shaped copy with
real units, a student saving throughout): **2.3 s** server-side, client gap
2.6 s, all 37 acknowledged saves present; rollback 2.7 s, 35/35 present and the
saves made after migration carried back.

Safety: refuses if the new directory exists or the service is not healthy;
validates the new Caddyfile and checks no old path remains before stopping
anything; automatic revert (old units, old database untouched) if the copy or
the post-start check fails; old database made read-only afterwards so a
mistaken start of the old layout cannot diverge; nothing is deleted.

Rollback (any time): `migrate_storage.sh rollback storage/production.conf`
copies the current database back to `/var/tmp`, restores the old units, and
restarts (2.7 s rehearsed). Progress made after the migration is kept.

## After migration
- Deploy scripts: pass `DEPLOY_ROOT=/home/graham/glon-languages-prod` (the
  Mandarin release scripts already read it); older scripts hard-code the old
  path and are historical.
- Backup config `dest` stays `~/glon-backups`; set `db` to the new path.
- Health check: replace the `tmpfiles.paths` entries with the new locations.

## Recommended order (each step needs approval)
1. tmpfiles exclusion (Step 1) — now.
2. Backups and health timers installed, first off-server pull verified.
3. Migration in a quiet window (not during Quin's recording sessions or a class),
   immediately after a fresh backup.
