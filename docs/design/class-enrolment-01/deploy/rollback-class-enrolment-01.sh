#!/usr/bin/env bash
# Roll back GL-LANGUAGES-CLASS-ENROLMENT-01/01A (pilot-12) to Pilot-11.
#   rollback-class-enrolment-01.sh TS [--allow-active-nonenglish] [--allow-supplementary]
#
# Database is NOT restored (student progress/sessions/enrolment history are
# preserved). Because Pilot-11 does not enforce class, primary-course or
# supplementary-course access (including read-side course restrictions),
# rollback refuses unless the affected access is explicitly allowed:
#   * active primary enrolments in a non-default course require
#     --allow-active-nonenglish;
#   * any supplementary_course_access rows (active or historical) or any
#     progress rows outside the active primary/supplementary authorisation
#     require --allow-supplementary (these would otherwise become readable via
#     Pilot-11's unchecked /api/sync?course=);
#   * on a forced rollback, affected sessions are revoked and SQLite
#     BEFORE INSERT/UPDATE triggers on student_lessons require a matching
#     ACTIVE primary OR supplementary grant so Pilot-11 cannot save progress
#     for unassigned students or unassigned courses.
# Re-deploying class-enrolment drops the write guards and restores HTTP 403
# read and write enforcement.
set -euo pipefail
TS=${1:?usage: rollback-class-enrolment-01.sh TS [--allow-active-nonenglish] [--allow-supplementary]}
shift
ALLOW_NONENGLISH=""
ALLOW_SUPP=""
for arg in "$@"; do
  case "$arg" in
    --allow-active-nonenglish) ALLOW_NONENGLISH="--allow-active-nonenglish" ;;
    --allow-supplementary) ALLOW_SUPP="--allow-supplementary" ;;
    *) echo "STOP: unknown option $arg"; exit 1 ;;
  esac
done
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
APP11=0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8
OLD=20261215-srs9-pilot-11
[ -f "$S/app9457.glon.pre-class-enrolment-$TS" ] && [ -d "$S/web.pre-class-enrolment-$TS" ] || { echo "no pilot-11 backup for $TS"; exit 1; }

# Preflight: refuse silently removing primary or supplementary/read restrictions.
python3 -I - "$S/private-card-accounts/accounts.db" "${ALLOW_NONENGLISH:-}" "${ALLOW_SUPP:-}" <<'PY'
import sqlite3, sys
db_path, allow_noneng, allow_supp = sys.argv[1], sys.argv[2], sys.argv[3]
db = sqlite3.connect(db_path)
def table_exists(name):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())
active_nonenglish = 0
supp_total = 0
active_supp = 0
off_primary = 0
if table_exists("class_enrolments") and table_exists("classes"):
    active_nonenglish = db.execute("SELECT COUNT(*) FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.status='active' AND c.course_id<>'cantonese-foundations'").fetchone()[0]
if table_exists("supplementary_course_access"):
    supp_total = db.execute("SELECT COUNT(*) FROM supplementary_course_access").fetchone()[0]
    active_supp = db.execute("SELECT COUNT(*) FROM supplementary_course_access WHERE status='active'").fetchone()[0]
if table_exists("student_lessons") and table_exists("class_enrolments") and table_exists("classes"):
    supp_clause = ""
    if table_exists("supplementary_course_access"):
        supp_clause = " AND NOT EXISTS (SELECT 1 FROM supplementary_course_access a WHERE a.student_id=l.student_id AND a.status='active' AND a.course_id=l.course_id)"
    off_primary = db.execute(
        "SELECT COUNT(*) FROM student_lessons l WHERE NOT EXISTS ("
        "SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id "
        "WHERE e.student_id=l.student_id AND e.status='active' AND c.course_id=l.course_id)" + supp_clause
    ).fetchone()[0]
db.close()
blocked = []
if active_nonenglish and allow_noneng != '--allow-active-nonenglish':
    blocked.append("%d active primary enrolment(s) use a non-default course" % active_nonenglish)
if (supp_total or off_primary) and allow_supp != '--allow-supplementary':
    blocked.append("%d supplementary access row(s) (%d active) and %d off-primary progress row(s) require --allow-supplementary" % (supp_total, active_supp, off_primary))
if blocked:
    print("STOP: " + "; ".join(blocked) + ".")
    print("Pilot-11 cannot enforce primary/supplementary course access (including read-side /api/sync?course= restriction).")
    print("Move/end/revoke affected access with the class dashboard first, or pass explicit allow flags to install the write guard, revoke affected sessions and accept the read-side limitation.")
    sys.exit(1)
print("rollback preflight: active non-default primary=%d supplementary_total=%d active_supp=%d off_primary_progress=%d flags=%s/%s" % (
    active_nonenglish, supp_total, active_supp, off_primary, bool(allow_noneng), bool(allow_supp)))
PY

[ -n "$UNIT" ] && systemctl --user stop "$UNIT"

# Preserve progress; revoke affected sessions; install DB write guards that
# admit an active primary OR active supplementary course grant.
python3 -I - "$S/private-card-accounts/accounts.db" "$ALLOW_NONENGLISH" "$ALLOW_SUPP" <<'PY'
import sqlite3, sys
db_path, allow_noneng, allow_supp = sys.argv[1], sys.argv[2], sys.argv[3]
db = sqlite3.connect(db_path)
db.execute("BEGIN IMMEDIATE")
def table_exists(name):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())
revoked = 0
if table_exists("class_enrolments") and table_exists("classes"):
    cur = db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL AND student_id IN (SELECT e.student_id FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.status='active' AND c.course_id<>'cantonese-foundations')")
    revoked += cur.rowcount
    db.execute("""CREATE TRIGGER IF NOT EXISTS rollback_course_enrolment_guard_ins
BEFORE INSERT ON student_lessons
WHEN NOT EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=NEW.student_id AND e.status='active' AND c.course_id=NEW.course_id)
 AND NOT EXISTS (SELECT 1 FROM supplementary_course_access a WHERE a.student_id=NEW.student_id AND a.status='active' AND a.course_id=NEW.course_id)
BEGIN SELECT RAISE(ABORT,'course enrolment required'); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS rollback_course_enrolment_guard_upd
BEFORE UPDATE ON student_lessons
WHEN NOT EXISTS (SELECT 1 FROM class_enrolments e JOIN classes c ON c.id=e.class_id WHERE e.student_id=NEW.student_id AND e.status='active' AND c.course_id=NEW.course_id)
 AND NOT EXISTS (SELECT 1 FROM supplementary_course_access a WHERE a.student_id=NEW.student_id AND a.status='active' AND a.course_id=NEW.course_id)
BEGIN SELECT RAISE(ABORT,'course enrolment required'); END""")
    if allow_supp == '--allow-supplementary' and table_exists("supplementary_course_access"):
        cur = db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL AND student_id IN (SELECT student_id FROM supplementary_course_access)")
        revoked += cur.rowcount
db.commit()
print("rollback guards installed; affected sessions revoked:", revoked)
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
