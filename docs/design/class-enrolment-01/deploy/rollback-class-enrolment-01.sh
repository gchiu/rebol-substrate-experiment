#!/usr/bin/env bash
# Roll back GL-LANGUAGES-CLASS-ENROLMENT-01 (pilot-12) to Pilot-11.
#   rollback-class-enrolment-01.sh TS
#   rollback-class-enrolment-01.sh TS --allow-active-nonenglish
#
# Database is NOT restored (student progress/sessions are preserved). Because
# Pilot-11 does not enforce class enrolment, rollback:
#   * refuses to proceed if any active class enrolment uses a non-default course
#     (for example yue-for-mandarin-01) unless --allow-active-nonenglish is
#     explicitly supplied;
#   * revokes sessions for active non-default-course students when forced;
#   * installs SQLite BEFORE INSERT/UPDATE triggers on student_lessons that
#     require a matching active class enrolment, so Pilot-11 cannot save
#     progress for unassigned students or into an unassigned course.
# Re-deploying class-enrolment drops those guards and restores 403 enforcement.
set -euo pipefail
TS=${1:?usage: rollback-class-enrolment-01.sh TS [--allow-active-nonenglish]}
FORCE=${2:-}
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
APP11=0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8
OLD=20261215-srs9-pilot-11
[ "$FORCE" = "" ] || [ "$FORCE" = "--allow-active-nonenglish" ] || { echo "STOP: unknown option $FORCE"; exit 1; }
[ -f "$S/app9457.glon.pre-class-enrolment-$TS" ] && [ -d "$S/web.pre-class-enrolment-$TS" ] || { echo "no pilot-11 backup for $TS"; exit 1; }

# Preflight: refuse silently removing course-access restrictions.
python3 -I - "$S/private-card-accounts/accounts.db" "${FORCE:-}" <<'PY'
import sqlite3, sys
db_path, force = sys.argv[1], sys.argv[2]
db = sqlite3.connect(db_path)
has = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='class_enrolments'").fetchone()
count = 0
if has:
    count = db.execute("SELECT COUNT(*) FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.status='active' AND c.course_id<>'cantonese-foundations'").fetchone()[0]
db.close()
if count and force != '--allow-active-nonenglish':
    print("STOP: %d active enrolment(s) use a non-default course; Pilot-11 cannot enforce class edition access." % count)
    print("Move/end those enrolments with the class dashboard first, or pass --allow-active-nonenglish explicitly to install the write guard and revoke their sessions.")
    sys.exit(1)
print("rollback preflight: active non-default enrolments = %d, force=%s" % (count, bool(force)))
PY

[ -n "$UNIT" ] && systemctl --user stop "$UNIT"

# Preserve progress; revoke active non-default sessions when forced; install
# DB write guards that remain effective under Pilot-11.
python3 -I - "$S/private-card-accounts/accounts.db" <<'PY'
import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
has = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='class_enrolments'").fetchone()
revoked = 0
if has:
    cur = db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL AND student_id IN (SELECT e.student_id FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.status='active' AND c.course_id<>'cantonese-foundations')")
    revoked = cur.rowcount
    db.execute("""CREATE TRIGGER IF NOT EXISTS rollback_course_enrolment_guard_ins
BEFORE INSERT ON student_lessons
WHEN NOT EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=NEW.student_id AND e.status='active' AND c.course_id=NEW.course_id)
BEGIN SELECT RAISE(ABORT,'course enrolment required'); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS rollback_course_enrolment_guard_upd
BEFORE UPDATE ON student_lessons
WHEN NOT EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=NEW.student_id AND e.status='active' AND c.course_id=NEW.course_id)
BEGIN SELECT RAISE(ABORT,'course enrolment required'); END""")
db.commit()
print("rollback guards installed; non-default active sessions revoked:", revoked)
db.close()
PY

cp --remove-destination "$S/app9457.glon.pre-class-enrolment-$TS" "$S/app9457.glon"
mv "$S/web" "$S/web.failed-class-enrolment-$TS"
mv "$S/web.pre-class-enrolment-$TS" "$S/web"
[ "$(sha256sum < "$S/app9457.glon" | cut -c1-64)" = "$APP11" ] && echo "app is pilot-11"
grep -q "$OLD" "$S/web/version.js" && echo "web tree is pilot-11"
if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  sleep 3
  systemctl --user is-active "$UNIT"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -o "$OLD" && echo "backend serving pilot-11"
  body=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' "https://127.0.0.1:$PORT/api/account/password")
  printf '%s' "$body" | grep -q 'login required' && echo "pilot-11 password endpoint active"
  code=$(curl -sk --max-time 10 -o /dev/null -w '%{http_code}' -H 'X-Glon-Teacher: 1' "https://127.0.0.1:$PORT/api/teacher/classes")
  echo "pilot-11 has no class API (HTTP $code)"
fi
