#!/usr/bin/env bash
# Content-only deploy for GL-LANGUAGES-MANDARIN-RELEASE-01
# (complete 48-lesson Mandarin edition on the deployed Pilot-12 account app).
#
#   deploy-mandarin-content-01.sh SRC            # read-only preflight
#   deploy-mandarin-content-01.sh SRC --apply    # backup, stage, swap, verify
#
# SRC is the committed candidate root, e.g.
#   docs/design/mandarin-release-01/candidate
#
# The candidate contains only the Mandarin edition content/metadata plus the
# four edition-local build/cache metadata files (version.js, sw.js,
# preview.html, student/index.html) whose build id is bumped from
# 20261216-srs9-pilot-12 to 20261218-mandarin-release-01. The runtime app,
# SQLite database, account code, teacher interface, English course and root
# shared audio manifest are never modified. No service restart is required:
# static files are served with no-store and the Mandarin service worker
# observes the bumped cache version on its next check.
set -euo pipefail
SRC=$(cd "$1" && pwd); APPLY=${2:-}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
ROOT=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
if [ -z "${DEPLOY_PORT+x}" ] && [ "$ROOT" != "/var/tmp/glon-card-accounts-stage" ]; then
  echo "STOP: DEPLOY_PORT is required when DEPLOY_ROOT is not the production root (use 0 for offline rehearsal)" >&2
  exit 1
fi
PORT=${DEPLOY_PORT:-9455}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
BASELINE=${DEPLOY_BASELINE:-$REPO/docs/design/mandarin-release-01/baseline/production-baseline.json}
TOOL=$(cd "$(dirname "$0")" && pwd)/mandarin_content_release.py
TS=$(date -u +%Y%m%dT%H%M%SZ)
say() { printf '%s\n' "$*"; }
fail() { say "STOP: $*"; exit 1; }
[ -f "$TOOL" ] || fail "missing release tool: $TOOL"
[ -f "$BASELINE" ] || fail "missing baseline: $BASELINE"
[ -f "$SRC/SHA256SUMS" ] || fail "missing candidate SHA256SUMS: $SRC"

say "preflight: content-only Mandarin release $TS on $ROOT"
python3 "$TOOL" preflight --repo "$REPO" --candidate "$SRC" --root "$ROOT" --baseline "$BASELINE" || fail "preflight failed"
[ "$APPLY" = "--apply" ] || { say "dry run: nothing changed"; exit 0; }

say "apply: backup + stage + atomic swap (live files untouched until swap)"
OUT=$(python3 "$TOOL" apply --repo "$REPO" --candidate "$SRC" --root "$ROOT" --baseline "$BASELINE" --ts "$TS") || fail "apply failed (live preserved; inspect marker)"
say "$OUT"
RECORD="$ROOT/backups/mandarin-release-01-pre-$TS/record.json"
[ -f "$RECORD" ] || fail "deployment record missing after apply: $RECORD"

# Read-only loopback smoke against an active service. In dry rehearsals set
# DEPLOY_UNIT="" DEPLOY_PORT=<test port> or DEPLOY_PORT=0 to skip.
RUN_SMOKE=0
if [ "$PORT" != "0" ]; then
  if [ -z "$UNIT" ]; then
    RUN_SMOKE=1
  elif systemctl --user is-active --quiet "$UNIT"; then
    RUN_SMOKE=1
  else
    say "note: unit $UNIT is not active; skipping loopback smoke"
  fi
fi
if [ "$RUN_SMOKE" = "1" ]; then
  if python3 "$TOOL" smoke --repo "$REPO" --root "$ROOT" --baseline "$BASELINE" --port "$PORT"; then
    say "smoke ok on loopback port $PORT"
  else
    say "STOP: smoke failed after swap; rolling back to pre-release edition"
    RB_TS=$(date -u +%Y%m%dT%H%M%SZ)
    python3 "$TOOL" rollback --repo "$REPO" --root "$ROOT" --record "$RECORD" --ts "$RB_TS" || fail "automatic rollback failed; inspect $ROOT/ROLLBACK-MANDARIN-INCOMPLETE.json"
    fail "smoke failed; automatic rollback completed at $RB_TS"
  fi
fi
say "deployed $TS: 48 lessons, 2,531 manifest entries; rollback record $RECORD"
