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
# refuses, with no override flag, when any preserved student_lessons row:
#   * belongs to an inactive/quarantined or missing student account; or
#   * belongs to an active student and is outside every active authorised
#     course (active primary enrolment in an active class with an active course
#     edition, or an active supplementary grant with an active course edition).
# This covers ended primary enrolments, transferred-back history, revoked
# supplementary progress, archived classes and unassigned students.  The check
# is repeated while holding SQLite BEGIN EXCLUSIVE across session revocation,
# write-guard installation and the app/web switch, so eligibility cannot change
# between the final check and the switch.
#
# The acknowledgement flags apply ONLY to otherwise-safe preserved
# configurations, and never override exposure:
#   * --allow-active-nonenglish: active primary enrolment uses a non-default
#     course and all its progress is authorised;
#   * --allow-supplementary: supplementary_course_access rows (or authorised
#     supplementary-course progress) exist and all progress is authorised.
#
# On an allowed rollback, every active session is revoked and SQLite
# BEFORE INSERT/UPDATE/DELETE triggers on student_lessons admit writes only for
# an active student with an active primary or active supplementary course
# authorisation.  Re-deploying the corrected Pilot-12 candidate (forward
# recovery) drops the guards and restores HTTP 403 read/write enforcement.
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
[ -f "$GUARD" ] || { echo "STOP: missing rollback guard helper $GUARD"; exit 1; }
[ -f "$S/app9457.glon.pre-class-enrolment-$TS" ] && [ -d "$S/web.pre-class-enrolment-$TS" ] || { echo "no pilot-11 backup for $TS"; exit 1; }

# Read-only preflight while the candidate is still serving.  Any refusal leaves
# the candidate files, database, triggers and running service untouched.
python3 -I "$GUARD" check "$DB" ${ALLOW_NONENGLISH:+$ALLOW_NONENGLISH} ${ALLOW_SUPP:+$ALLOW_SUPP}

STOPPED=0
restart_if_stopped() {
  if [ "$STOPPED" = "1" ] && [ -n "$UNIT" ]; then
    systemctl --user start "$UNIT" >/dev/null 2>&1 || true
    STOPPED=0
  fi
}
trap 'rc=$?; if [ $rc -ne 0 ]; then restart_if_stopped; fi' EXIT

[ -n "$UNIT" ] && { systemctl --user stop "$UNIT"; STOPPED=1; }

set +e
python3 -I "$GUARD" apply "$DB" "$S" "$TS" "$APP11" "$OLD" \
  ${ALLOW_NONENGLISH:+$ALLOW_NONENGLISH} ${ALLOW_SUPP:+$ALLOW_SUPP}
rc=$?
set -e
if [ "$rc" -ne 0 ]; then
  echo "STOP: rollback refused or failed; candidate files and database left unchanged"
  restart_if_stopped
  exit 1
fi

if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  STOPPED=0
  sleep 3
  systemctl --user is-active "$UNIT"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -o "$OLD" && echo "backend serving pilot-11"
  body=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' "https://127.0.0.1:$PORT/api/account/password")
  printf '%s' "$body" | grep -q 'login required' && echo "pilot-11 password endpoint active"
  code=$(curl -sk --max-time 10 -o /dev/null -w '%{http_code}' -H 'X-Glon-Teacher: 1' "https://127.0.0.1:$PORT/api/teacher/classes")
  echo "pilot-11 has no class API (HTTP $code)"
fi
