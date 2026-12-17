#!/usr/bin/env bash
# Roll back GL-LANGUAGES-CLASS-ENROLMENT-01/01A/MANDARIN-03 (pilot-12) to Pilot-11.
#   rollback-class-enrolment-01.sh TS [--allow-active-nonenglish] [--allow-supplementary]
#
# The database is NOT restored: student records, passwords, class/primary and
# supplementary enrolment history, progress and SRS rows are preserved.  Student
# status is never temporarily changed.
#
# Pilot-11 does not enforce class, primary-course or supplementary-course
# access, including read-side /api/sync?course=.  Rollback therefore ALWAYS
# refuses, with no override flag, when any preserved student_lessons row belongs
# to an inactive/quarantined/missing account or to an active student outside
# every active authorised course.  The production database has historical
# progress for archived/quarantined accounts, so Pilot-11 rollback is prohibited
# there; production recovery is forward redeploy.
#
# The acknowledgement flags apply ONLY to otherwise-safe preserved
# configurations and never override exposure.  The check is repeated while
# holding SQLite BEGIN EXCLUSIVE; session revocation and INSERT/UPDATE/DELETE
# write guards are COMMITTED before any Pilot-11 file is installed, and the
# exclusive SQLite lock stays held across the filesystem switch.  An interrupted
# rollback therefore cannot leave Pilot-11 serving unguarded; recover with
# recover-class-enrolment-01.sh --apply.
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
DB="$S/private-card-accounts/accounts.db"
GUARD="$(cd "$(dirname "$0")" && pwd)/rollback_guard.py"
sha256() { sha256sum < "$1" | cut -c1-64; }
[ -f "$GUARD" ] || { echo "STOP: missing rollback guard helper $GUARD"; exit 1; }
[ ! -e "$S/DEPLOY-INCOMPLETE.json" ] || { echo "STOP: incomplete deployment marker exists; run recover-class-enrolment-01.sh --apply first"; exit 1; }
[ ! -e "$S/ROLLBACK-INCOMPLETE.json" ] || { echo "STOP: incomplete rollback marker exists; run recover-class-enrolment-01.sh --apply first"; exit 1; }
[ -f "$S/app9457.glon.pre-class-enrolment-$TS" ] && [ -d "$S/web.pre-class-enrolment-$TS" ] || { echo "no pilot-11 backup for $TS"; exit 1; }
# Validate the named backup is actually a Pilot-11 rollback point BEFORE stopping
# the running candidate (a forward-recovery deploy backup is Pilot-12).
[ "$(sha256 "$S/app9457.glon.pre-class-enrolment-$TS")" = "$APP11" ] || { echo "STOP: backup for $TS is not the published Pilot-11 app; forward-recovery backups are not Pilot-11 rollback points"; exit 1; }
grep -q "$OLD" "$S/web.pre-class-enrolment-$TS/version.js" 2>/dev/null || { echo "STOP: backup web tree for $TS is not published Pilot-11"; exit 1; }

# Read-only preflight while the candidate is still serving.  Any refusal leaves
# the candidate files, database, triggers and running service untouched.
python3 -I "$GUARD" check "$DB" ${ALLOW_NONENGLISH:+$ALLOW_NONENGLISH} ${ALLOW_SUPP:+$ALLOW_SUPP}

STOPPED=0
restart_candidate() {
  if [ "$STOPPED" = "1" ] && [ -n "$UNIT" ]; then
    systemctl --user start "$UNIT" >/dev/null 2>&1 || true
    STOPPED=0
  fi
}
[ -n "$UNIT" ] && { systemctl --user stop "$UNIT"; STOPPED=1; }

set +e
python3 -I "$GUARD" apply "$DB" "$S" "$TS" "$APP11" "$OLD" \
  ${ALLOW_NONENGLISH:+$ALLOW_NONENGLISH} ${ALLOW_SUPP:+$ALLOW_SUPP}
rc=$?
set -e
if [ "$rc" -ne 0 ]; then
  if [ "$rc" -eq 3 ] && [ ! -e "$S/ROLLBACK-INCOMPLETE.json" ]; then
    echo "STOP: rollback refused atomically; candidate files and database left unchanged"
    restart_candidate
    exit 1
  fi
  echo "STOP: rollback interrupted/failed; service left stopped and candidate safety preserved. Run recover-class-enrolment-01.sh --apply"
  exit 1
fi

if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  STOPPED=0
  sleep 3
  if ! systemctl --user is-active "$UNIT"; then
    systemctl --user stop "$UNIT" || true
    echo "STOP: Pilot-11 service failed to become active after guarded rollback; service stopped"
    exit 1
  fi
  resp=$(curl -sk --max-time 10 -w '\n%{http_code}' "https://127.0.0.1:$PORT/version.js") || resp=""
  code=${resp##*$'\n'}; body=${resp%$'\n'*}
  [ "$code" = "200" ] && case "$body" in *"$OLD"*) echo "backend serving pilot-11" ;; esac
  resp=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' -w '\n%{http_code}' "https://127.0.0.1:$PORT/api/account/password") || resp=""
  code=${resp##*$'\n'}; body=${resp%$'\n'*}
  [ "$code" = "401" ] && case "$body" in *"login required"*) echo "pilot-11 password endpoint active" ;; esac
  code=$(curl -sk --max-time 10 -o /dev/null -w '%{http_code}' -H 'X-Glon-Teacher: 1' "https://127.0.0.1:$PORT/api/teacher/classes")
  echo "pilot-11 has no class API (HTTP $code)"
fi
