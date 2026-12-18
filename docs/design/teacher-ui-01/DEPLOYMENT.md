# TEACHER-UI-01 — minimal application-only deployment and recovery procedure

Date: 2026-12-18
Branch: `teacher-ui-01` (corrections after Claude independent acceptance at
`9869d40a6673038918de48c5fd437bf47119f9a7`)
Status: **prepared procedure only — DO NOT RUN until Claude's targeted
re-acceptance and explicit operator approval. Production Pilot-12 is
unchanged. No deployment was performed by the implementer.**

## 1. Scope and safety boundary

This is an application-only overlay on the live Pilot-12 Glon Languages
service. It retains the current runtime, SQLite module, database schema and
every student row, session, lesson/SRS progress, class/enrolment and
supplementary history. It changes only three files:

| Overlay file | Role | Corrected SHA-256 |
|---|---|---|
| `docs/design/teacher-ui-01/candidate/app9457.glon` | Teacher list/progress handlers only; same server runtime and `http/listen 9455` | `9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4` |
| `docs/design/teacher-ui-01/candidate/web/classroom/teacher.html` | New scalable teacher page (Overview/Students/Classes/Progress; mobile-safe wrapping/drawer) | `5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167` |
| `docs/design/teacher-ui-01/candidate/web/classroom/progress.html` | Classic teacher dashboard retained; only adds path-aware `APP_BASE` for loopback/experimental prefix (root `/classroom/` behaviour unchanged) | `832b3494c48382002e685ad79f5faa9ee8ef434f4f585ca52db36592bb3d7a10` |

Expected live Pilot-12 baseline app before deployment:
`5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4`
(accepted Pilot-12 `app9457.glon`). Classic dashboard baseline copy:
`2e94b7f83e6e2e522ab3b7207f42abe29587bf3c5846ce83096fe7e80761da69`
(or the live Pilot-12 copy if it differs only by the approved overlay).

Do **not** modify:

- student-facing files, course content, lessons, audio, bundles, tutorials,
  service workers or version/build files;
- the Glon runtime binary, `glon-lib`, SQLite module or any runtime limits;
- the Caddy/root edge config in this app-only step (the prepared
  `/experimental/teacher-ui-01/` snippet is a separate operator step);
- the database schema or any student/account data.

The classic dashboard must remain available at `/classroom/progress.html`; the
new page is `/classroom/teacher.html`. No schema migration or DB restore is
part of deployment or rollback.

## 2. Operator preflight (read-only; stop on any mismatch)

Set the live paths/unit from the operator's deployment record (do not guess):

```sh
REPO=/home/graham/repos/glon-acct-r
CAND="$REPO/docs/design/teacher-ui-01/candidate"
PROD_ROOT=${PROD_ROOT:?set live Glon Languages application root}
WEB=${PROD_WEB:-$PROD_ROOT/web}
APP=${PROD_APP:?set live app9457.glon path}
DB=${PROD_DB:?set live accounts.db path}
SERVICE=${SERVICE:?set live user service unit name}
TEACHER_API_BASE=${TEACHER_API_BASE:?set LIVE TEACHER API BASE FROM OPERATOR RECORD}
TEACHER_CURL_CONFIG=${TEACHER_CURL_CONFIG:?set mode-0600 curl config with teacher auth}
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BK=${BACKUP_DIR:-/home/graham/glon-languages/backups}/teacher-ui-01-$STAMP
```

Current Pilot-12 production values confirmed by independent acceptance
(operator must still verify before running): `PROD_ROOT=/var/tmp/glon-card-accounts-stage`,
`APP=$PROD_ROOT/app9457.glon`, `WEB=$PROD_ROOT/web`,
`DB=$PROD_ROOT/private-card-accounts/accounts.db`,
`SERVICE=glon-accounts-staging.service` (a **user** systemd unit; use
`systemctl --user` consistently).

Use committed overlay files (prefer `git archive 6a46548e` from the
`teacher-ui-01` branch), not a mutable working tree. `TEACHER_CURL_CONFIG` is
a mode-0600 curl config file supplying the operator's existing live teacher
authentication (and any internal header required by the operator-confirmed
`TEACHER_API_BASE`); never put credentials on a command line or in logs.

Confirm the target is the live Pilot-12 service (not staging/preview) from the
unit's `ExecStart`, `systemctl --user show "$SERVICE" -p MainPID -p ActiveState -p NRestarts`,
`ss -ltnp` and `/proc/<PID>/cwd`; record the current main PID and service
state. Then verify hashes, targeted branch/commit, and free disk/SQLite
integrity using Python's built-in `sqlite3` module (the `sqlite3` command-line
utility is not installed on the VPS):

```sh
sha256sum "$CAND/app9457.glon" \
          "$CAND/web/classroom/teacher.html" \
          "$CAND/web/classroom/progress.html" \
          "$APP" "$WEB/classroom/progress.html" 2>/dev/null || true
test "$(sha256sum "$CAND/app9457.glon" | awk '{print $1}')" = \
     9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4
test "$(sha256sum "$CAND/web/classroom/teacher.html" | awk '{print $1}')" = \
     5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167
test "$(sha256sum "$CAND/web/classroom/progress.html" | awk '{print $1}')" = \
     832b3494c48382002e685ad79f5faa9ee8ef434f4f585ca52db36592bb3d7a10
# Live app must be the accepted Pilot-12 baseline before the overlay:
test "$(sha256sum "$APP" | awk '{print $1}')" = \
     5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4
# Confirm only expected mutable/immutable state and enough free space:
df -h / "$PROD_ROOT"
stat -c '%U:%G %a %h %n' "$APP" "$WEB/classroom/progress.html" 2>/dev/null || true
python3 - "$DB" <<'PY'
import sqlite3, sys
from pathlib import Path
uri = Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
con = sqlite3.connect(uri, uri=True, timeout=30)
try:
    row = con.execute("PRAGMA integrity_check").fetchone()
    assert row and row[0] == "ok", row
    print("integrity_check:", row[0])
finally:
    con.close()
PY
```

The corrected app has **557** `func` literals (three fewer than the accepted
`9869d40a` candidate's 560) and must load under the existing production
server-profile runtime; this was verified on the isolated preview/runtime.
Do not add runtime limits or function sites to work around `site_table_full`.

## 3. Backup before any install (mode 0700; database untouched)

```sh
umask 077
mkdir -p "$BK"
cp -a "$APP" "$BK/app9457.glon.pre"
cp -a "$WEB/classroom/progress.html" "$BK/progress.html.pre" 2>/dev/null || true
[ -e "$WEB/classroom/teacher.html" ] && cp -a "$WEB/classroom/teacher.html" "$BK/teacher.html.pre" || true
# Consistent SQLite backup using Python's built-in sqlite3 module and backup API
# (no sqlite3 CLI; do not copy live WAL files):
python3 - "$DB" "$BK/accounts.db" <<'PY'
import sqlite3, sys
from pathlib import Path
src = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.execute("PRAGMA journal_mode=DELETE")
assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
dst.close(); src.close()
PY
# Record the existing legacy teacher listings before any install (for comparison in step 4):
curl --fail --silent --show-error --config "$TEACHER_CURL_CONFIG" \
     -H 'Accept: application/json' \
     -o "$BK/teacher-students.before.json" \
     "$TEACHER_API_BASE/api/teacher/students"
curl --fail --silent --show-error --config "$TEACHER_CURL_CONFIG" \
     -H 'Accept: application/json' \
     -o "$BK/teacher-progress.before.json" \
     "$TEACHER_API_BASE/api/teacher/progress"
sha256sum "$APP" "$WEB/classroom/progress.html" "$BK/app9457.glon.pre" \
          "$BK/progress.html.pre" "$BK/accounts.db" \
          "$BK/teacher-students.before.json" "$BK/teacher-progress.before.json" \
          | tee "$BK/SHA256SUMS"
stat -c '%a %s %n' "$BK" "$BK"/* | tee "$BK/STAT"
```

Record the pre-deploy database file/WAL/SHM hashes/timestamps and student row
counts. Keep the backup and the original database in place; do not delete
backups or student data during deployment. Do not restore the database unless
an unrelated data incident is separately approved — this overlay changes no
schema or data.

## 4. Stage and atomically install only the three overlay files

Create new inodes next to the targets and rename atomically; preserve existing
ownership/mode where possible. Do not edit files through hardlinks in place.

```sh
# Stage in the same filesystem directories, then rename.
cp "$CAND/app9457.glon" "$APP.new.$STAMP"
chown --reference="$APP" "$APP.new.$STAMP" 2>/dev/null || true
chmod --reference="$APP" "$APP.new.$STAMP"

cp "$CAND/web/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"
chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP" 2>/dev/null || true
chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"

cp "$CAND/web/classroom/teacher.html" "$WEB/classroom/teacher.html.new.$STAMP"
chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/teacher.html.new.$STAMP" 2>/dev/null || true
chmod 0644 "$WEB/classroom/teacher.html.new.$STAMP"

mv -f "$APP.new.$STAMP" "$APP"
mv -f "$WEB/classroom/progress.html.new.$STAMP" "$WEB/classroom/progress.html"
mv -f "$WEB/classroom/teacher.html.new.$STAMP" "$WEB/classroom/teacher.html"
```

No student-facing file, course/tutorial asset, runtime binary, SQLite library
or database file is copied or edited. The classic `/classroom/progress.html`
continues to exist and serve the existing dashboard; `/classroom/teacher.html`
is the new optional overview/students/classes/progress page.

## 5. Controlled service restart and smoke checks

The Glon app is loaded at process start, so the operator restarts only the
live user service after installation and waits for it to become active. The
classroom service is a **user** systemd unit; use `systemctl --user`
consistently (no system-level `systemctl` fallback). Record the reason for the
restart and preserve `NRestarts` expectations in the deployment record.

```sh
systemctl --user show "$SERVICE" -p MainPID -p ActiveState -p NRestarts \
  -p ExecStart
# Controlled restart of the exact live user unit:
systemctl --user restart "$SERVICE"
sleep 2
systemctl --user is-active "$SERVICE"
```

Smoke (use loopback/internal teacher header only where the operator record
authorises it; never print credentials or tokens):

1. Service logs have no `** halted`, `site_table_full`, `service drain failed`,
   SQLite or bind errors; process stays active and listens on the expected
   loopback port.
2. Teacher page and classic dashboard return 200 with teacher auth:
   `GET /classroom/teacher.html` and `GET /classroom/progress.html`.
3. Teacher API parameters and legacy compatibility:
   - `GET /api/teacher/students?status=active&per_page=25&page=1` returns 200
     with legacy fields plus additive `q`, `course_id`, `sort`, `order`,
     `page`, `per_page`, `matched`, `pages`;
   - parameterless `GET /api/teacher/students` remains unchanged for the live
     Pilot-12 population (legacy shape/rows);
   - `GET /api/teacher/progress?per_page=25&page=1` returns 200;
   - malformed/overflow `page`/`per_page` and NUL/over-long `q` return 400.
4. Run the teacher-listing before/after comparison in the block below (capture
   the post-deploy listings before any student save smoke, so no data change
   can account for a difference). The additive fields (`q`, `course_id`,
   `sort`, `order`, `page`, `per_page`, `matched`, `pages` on list; `matched`,
   `page`, `per_page`, `pages` on progress) may be present after deployment,
   but the legacy fields and student rows/order must be identical.
5. Student-facing read/save smoke (using the operator-approved existing account
   or non-destructive synthetic check; do not create/alter genuine student
   accounts without approval): student page loads, sign-in/save/sync works,
   existing progress and session behaviour are preserved.
6. Verify database integrity with Python's `sqlite3` module, and verify row
   counts and backup hash are unchanged by the app overlay; record post-deploy
   file hashes and timings.
7. If the trusted `/experimental/teacher-ui-01/` path is also being activated,
   do that separately with the prepared snippet/helper and `SIGUSR1` per
   `docs/design/GL-LANGUAGES-TEACHER-UI-01.md` §7 and the release policy §10.8
   (never restart root Caddy for an edge-only change).

### Teacher listing before/after comparison (step 4)

```sh
curl --fail --silent --show-error --config "$TEACHER_CURL_CONFIG" \
     -H 'Accept: application/json' \
     -o "$BK/teacher-students.after.json" \
     "$TEACHER_API_BASE/api/teacher/students"
curl --fail --silent --show-error --config "$TEACHER_CURL_CONFIG" \
     -H 'Accept: application/json' \
     -o "$BK/teacher-progress.after.json" \
     "$TEACHER_API_BASE/api/teacher/progress"
python3 - "$BK" <<'PY'
import json, pathlib, sys
bk = pathlib.Path(sys.argv[1])
b = json.loads((bk / "teacher-students.before.json").read_text())
a = json.loads((bk / "teacher-students.after.json").read_text())
for k in ("filter", "total", "active", "students"):
    assert b.get(k) == a.get(k), "legacy student listing changed: %s" % k
bp = json.loads((bk / "teacher-progress.before.json").read_text())
ap = json.loads((bk / "teacher-progress.after.json").read_text())
assert bp.get("students") == ap.get("students"), "legacy progress listing changed"
print("teacher listings before/after identical (legacy fields/rows)")
PY
```

## 6. Recovery / rollback (application-only, no data rollback)

If smoke fails or the operator decides to recover, restore only the app and
the classic dashboard, move the new page into the rollback backup directory
(or restore a pre-existing page if one was backed up), and restart the same
user service. **Keep the live database and all student data in place**; do
not restore `accounts.db` from backup unless a separate data incident is
explicitly approved.

```sh
# Restore from the pre-deploy backup made in step 3 (new inode via atomic rename):
cp "$BK/app9457.glon.pre" "$APP.rollback.$STAMP"
chown --reference="$APP" "$APP.rollback.$STAMP" 2>/dev/null || true
chmod --reference="$APP" "$APP.rollback.$STAMP"
mv -f "$APP.rollback.$STAMP" "$APP"

cp "$BK/progress.html.pre" "$WEB/classroom/progress.html.rollback.$STAMP"
chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.rollback.$STAMP" 2>/dev/null || true
chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.rollback.$STAMP"
mv -f "$WEB/classroom/progress.html.rollback.$STAMP" "$WEB/classroom/progress.html"

# Move the deployed new page into the rollback backup directory (do not delete it).
if [ -e "$WEB/classroom/teacher.html" ]; then
    mv -f "$WEB/classroom/teacher.html" "$BK/teacher.html.removed-by-rollback.$STAMP"
fi
# If a page existed before deployment, restore that backed-up copy by atomic rename.
if [ -e "$BK/teacher.html.pre" ]; then
    cp "$BK/teacher.html.pre" "$WEB/classroom/teacher.html.restore.$STAMP"
    chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/teacher.html.restore.$STAMP" 2>/dev/null || true
    chmod --reference="$BK/teacher.html.pre" "$WEB/classroom/teacher.html.restore.$STAMP"
    mv -f "$WEB/classroom/teacher.html.restore.$STAMP" "$WEB/classroom/teacher.html"
fi

# Restart only the live user service:
systemctl --user restart "$SERVICE"
sleep 2
systemctl --user is-active "$SERVICE"
sha256sum "$APP" "$WEB/classroom/progress.html"
```

Rollback acceptance:

- `$APP` matches Pilot-12 baseline
  `5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4`;
- classic `/classroom/progress.html` works with teacher auth;
- student sign-in, save and sync work; existing account/progress counts and
  SQLite integrity are intact;
- service active with no halt/SQLite errors in logs;
- `/classroom/teacher.html` is no longer served (404) when it was absent before
  deployment; the deployed new page is retained at
  `$BK/teacher.html.removed-by-rollback.$STAMP` (or a pre-existing page is
  restored from `$BK/teacher.html.pre`); no student-facing/course/tutorial/
  runtime/SQLite/DB file was altered.

If the separate trusted preview edge route was activated, roll it back by
restoring the pre-change root Caddyfile and sending `SIGUSR1` to the root
Caddy `MainPID` (never restart it when `SIGUSR1` suffices); this app-only
rollback does not touch the root edge.

## 7. Approval and evidence

This procedure is prepared for operator execution after Claude's targeted
re-acceptance. No deployment, service restart, database backup/restore or
production change was performed by the implementer. Record the backup path,
pre/post hashes, service PID/restart reason, smoke results and operator
approval in the deployment record and OpenViking handover.
