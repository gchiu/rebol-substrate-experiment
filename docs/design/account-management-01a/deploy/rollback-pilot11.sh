#!/usr/bin/env bash
# Roll the live classroom back from pilot-11 to pilot-10.
#   rollback-pilot11.sh TS     (TS from deploy-pilot11.sh, also in LAST-DEPLOY-pilot11)
#
# Restores the published pilot-10 app and web tree by rename. The database is
# NOT restored: pilot-11 only adds password tables, and restoring the backup
# would lose student progress saved since deploy. The pilot-11 tree is kept as
# web.failed-pilot11-TS for diagnosis.
#
# Accounts awaiting a mandatory password change cannot be handled by pilot-10,
# which does not understand student_password_state. To make rollback safe:
#   1. every active session of a must-change account is revoked; and
#   2. a SQLite trigger rollback_must_change_guard aborts any new session insert
#      for a must-change account, so pilot-10 cannot log that account in or
#      bypass the forced change. Other accounts continue normally.
# The trigger and password state remain in the additive tables; deploying
# pilot-11 again drops the trigger and the forced change resumes normally.
set -euo pipefail
TS=${1:?usage: rollback-pilot11.sh TS}
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
APP10=bd91527c5fc8eef5bc7cff70056d8371d7796682d19ffb2792361ded0a501ce4
OLD=20261214-srs9-pilot-10
[ -f "$S/app9457.glon.pre-pilot11-$TS" ] && [ -d "$S/web.pre-pilot11-$TS" ] || { echo "no pilot-10 backup for $TS"; exit 1; }
[ -n "$UNIT" ] && systemctl --user stop "$UNIT"

# Preserve progress, revoke flagged sessions and install the guarded-block.
python3 -I - "$S/private-card-accounts/accounts.db" <<'PY'
import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
has_state = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='student_password_state'").fetchone()
flagged = 0
revoked = 0
if has_state:
    flagged = db.execute("SELECT COUNT(*) FROM student_password_state WHERE must_change_password=1").fetchone()[0]
    cur = db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL AND student_id IN (SELECT student_id FROM student_password_state WHERE must_change_password=1)")
    revoked = cur.rowcount
    db.execute("CREATE TRIGGER IF NOT EXISTS rollback_must_change_guard BEFORE INSERT ON sessions WHEN EXISTS (SELECT 1 FROM student_password_state WHERE student_id=NEW.student_id AND must_change_password=1) BEGIN SELECT RAISE(ABORT,'password change required'); END")
db.commit()
print("rollback guard: flagged accounts", flagged, "sessions revoked", revoked)
db.close()
PY

cp --remove-destination "$S/app9457.glon.pre-pilot11-$TS" "$S/app9457.glon"
mv "$S/web" "$S/web.failed-pilot11-$TS"
mv "$S/web.pre-pilot11-$TS" "$S/web"
[ "$(sha256sum < "$S/app9457.glon" | cut -c1-64)" = "$APP10" ] && echo "app is pilot-10"
grep -q "$OLD" "$S/web/version.js" && echo "web tree is pilot-10"
if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  sleep 3
  systemctl --user is-active "$UNIT"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -o "$OLD" && echo "backend serving pilot-10"
  body=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' "https://127.0.0.1:$PORT/api/account/password")
  printf '%s' "$body" | grep -q 'not found' && echo "pilot-10 route active (account password endpoint absent)"
fi
