#!/usr/bin/env bash
# Explicit recovery for an interrupted deploy-class-enrolment-01.sh or
# rollback-class-enrolment-01.sh.  Reads DEPLOY-INCOMPLETE.json or
# ROLLBACK-INCOMPLETE.json in DEPLOY_ROOT and restores a consistent fail-closed
# state.  The service is left stopped; rerun deploy (forward recovery) or
# start the verified service as instructed.
#
#   recover-class-enrolment-01.sh            # show plan only, changes nothing
#   recover-class-enrolment-01.sh --apply    # perform recovery
set -euo pipefail
APPLY=""
TS_ARG=""
for arg in "$@"; do
  case "$arg" in
    --apply) APPLY="--apply" ;;
    --*) echo "STOP: unknown option $arg"; exit 1 ;;
    *) TS_ARG="$arg" ;;
  esac
done
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
HELPER="$(cd "$(dirname "$0")" && pwd)/recover_guard.py"
[ -f "$HELPER" ] || { echo "STOP: missing recovery helper $HELPER"; exit 1; }
DM="$S/DEPLOY-INCOMPLETE.json"
RM="$S/ROLLBACK-INCOMPLETE.json"
if [ ! -e "$DM" ] && [ ! -e "$RM" ]; then
  echo "no incomplete deployment or rollback marker present"
  exit 0
fi
if [ -e "$DM" ] && [ -e "$RM" ]; then
  echo "STOP: both deploy and rollback incomplete markers exist; operator inspection required"
  exit 1
fi
MARKER="$DM"; [ -e "$RM" ] && MARKER="$RM"
if [ -n "$TS_ARG" ]; then
  python3 -I - "$MARKER" "$TS_ARG" <<'MARKPY'
import json, sys
m = json.load(open(sys.argv[1]))
if str(m.get("ts", "")) != sys.argv[2]:
    raise SystemExit("STOP: recovery marker timestamp %r does not match requested %r" % (m.get("ts"), sys.argv[2]))
MARKPY
fi
echo "recovery marker: $MARKER"
if [ "$APPLY" != "--apply" ]; then
  echo "dry run: would restore a consistent fail-closed state; pass --apply to execute"
  exit 0
fi
[ -n "$UNIT" ] && systemctl --user stop "$UNIT" || true
python3 -I "$HELPER" apply "$S"
echo "recovery applied; service left stopped (rerun deploy or start verified service)"
