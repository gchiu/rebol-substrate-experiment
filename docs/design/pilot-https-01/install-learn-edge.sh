#!/usr/bin/env bash
# Install the learn.tungjung.nz site block into the root edge Caddy.
# Run with sudo: sudo /var/tmp/glon-card-accounts-stage/edge/install-learn-edge.sh
set -euo pipefail

SNIPPET=/var/tmp/glon-card-accounts-stage/edge/learn.tungjung.nz.caddy
CA_SRC=/var/tmp/glon-card-accounts-stage/edge/glon-staging-root-ca.crt
ROOT=/etc/caddy/Caddyfile
CA_DST=/etc/caddy/glon-staging-root-ca.crt
CADDY=/home/graham/.local/bin/caddy
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP="/etc/caddy/Caddyfile.pre-glon-learn-${STAMP}"
CAND=$(mktemp "/tmp/Caddyfile.glon-learn.XXXXXX")

cleanup() { rm -f "$CAND"; }
trap cleanup EXIT

[ "$(id -u)" -eq 0 ] || { echo "run with sudo" >&2; exit 1; }
[ -f "$ROOT" ] && [ -f "$SNIPPET" ] && [ -f "$CA_SRC" ] || {
  echo "missing root Caddyfile, snippet or CA" >&2; exit 1;
}

install -m 600 "$ROOT" "$BACKUP"
install -m 644 "$CA_SRC" "$CA_DST"

cp "$ROOT" "$CAND"
if grep -q 'GLON-LEARN-PILOT-EDGE' "$CAND"; then
  : # already installed
elif grep -q 'learn\.tungjung\.nz' "$CAND"; then
  echo "an unmarked learn.tungjung.nz block already exists; refusing to duplicate" >&2
  echo "inspect $ROOT and remove/replace the old block first" >&2
  exit 2
else
  printf '\n' >> "$CAND"
  cat "$SNIPPET" >> "$CAND"
fi

# Validate the complete prospective config before replacing the live one.
"$CADDY" validate --config "$CAND" --adapter caddyfile
install -m 600 "$CAND" "$ROOT"

PID=$(pgrep -f '^/home/graham/.local/bin/caddy run --config /etc/caddy/Caddyfile' | head -1)
[ -n "$PID" ] || { echo "root Caddy process not found" >&2; exit 1; }
kill -USR1 "$PID"
sleep 3
kill -0 "$PID" || { echo "root Caddy stopped after reload" >&2; exit 1; }

echo "installed; backup: $BACKUP"
echo "reloaded root Caddy PID $PID"
