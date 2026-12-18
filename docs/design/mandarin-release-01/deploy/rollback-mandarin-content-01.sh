#!/usr/bin/env bash
# Roll back a deployed content-only Mandarin release to the Pilot-12 beginner
# edition, preserving the database, runtime, English/root files and student data.
#
#   rollback-mandarin-content-01.sh <TIMESTAMP_OR_RECORD_JSON> [--apply]
#
# If the argument is a timestamp, the record is
#   $DEPLOY_ROOT/backups/mandarin-release-01-pre-<TIMESTAMP>/record.json
set -euo pipefail
ARG=${1:?timestamp or record.json required}; APPLY=${2:-}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
ROOT=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
TOOL=$(cd "$(dirname "$0")" && pwd)/mandarin_content_release.py
if [ -f "$ARG" ]; then RECORD=$(cd "$(dirname "$ARG")" && pwd)/$(basename "$ARG"); else RECORD="$ROOT/backups/mandarin-release-01-pre-$ARG/record.json"; fi
[ -f "$RECORD" ] || { echo "STOP: rollback record missing: $RECORD"; exit 1; }
if [ "$APPLY" != "--apply" ]; then
  echo "rollback dry run: would restore Pilot-12 beginner edition from $RECORD"
  echo "re-run with --apply to perform the atomic rollback"
  exit 0
fi
TS=$(date -u +%Y%m%dT%H%M%SZ)
python3 "$TOOL" rollback --repo "$REPO" --root "$ROOT" --record "$RECORD" --ts "$TS"
