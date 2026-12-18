#!/usr/bin/env bash
# Recover an interrupted content-only Mandarin deploy or rollback (fail-closed).
#
#   recover-mandarin-content-01.sh            # show marker state, no changes
#   recover-mandarin-content-01.sh --apply    # recover to a consistent tree
set -euo pipefail
APPLY=${1:-}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
ROOT=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
BASELINE=${DEPLOY_BASELINE:-$REPO/docs/design/mandarin-release-01/baseline/production-baseline.json}
TOOL=$(cd "$(dirname "$0")" && pwd)/mandarin_content_release.py
if [ -f "$ROOT/DEPLOY-MANDARIN-INCOMPLETE.json" ]; then
  echo "incomplete deploy marker:"; cat "$ROOT/DEPLOY-MANDARIN-INCOMPLETE.json"
elif [ -f "$ROOT/ROLLBACK-MANDARIN-INCOMPLETE.json" ]; then
  echo "incomplete rollback marker:"; cat "$ROOT/ROLLBACK-MANDARIN-INCOMPLETE.json"
else
  echo "no incomplete Mandarin deploy/rollback marker"
  exit 0
fi
[ "$APPLY" = "--apply" ] || { echo "dry run: re-run with --apply to recover"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ)
python3 "$TOOL" recover --repo "$REPO" --root "$ROOT" --baseline "$BASELINE" --ts "$TS"
