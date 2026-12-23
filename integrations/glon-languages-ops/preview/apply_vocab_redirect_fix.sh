#!/usr/bin/env bash
# GL-LANG-OPS-JAN27 keep the vocabulary-01 preview's directory redirects under
# /experimental/vocabulary-01/ (the root edge strips that prefix, so file_server's
# "Location: /student/" sent browsers to the site root).
#
#   apply_vocab_redirect_fix.sh check|apply
#
# Adds   header >Location "^/" "/experimental/vocabulary-01/"   to the
# /pronunciation-review/record* handle and the catch-all handle (the Seyip and
# Taishanese handles already have it). Backs up, validates, reloads the
# loopback preview Caddy gracefully (SIGUSR1); restores the backup if the
# reload does not take. Touches nothing else.
set -euo pipefail
F=/var/tmp/glon-fsi-vocab-01-preview/Caddyfile
CADDY=$HOME/.local/bin/caddy
XDG="XDG_DATA_HOME=/var/tmp/glon-fsi-intermediate-preview/caddy-data/data XDG_CONFIG_HOME=/var/tmp/glon-fsi-intermediate-preview/caddy-data/config"
mkdir -p "$HOME/scratch"; NEW=$(mktemp "$HOME/scratch/vocab-caddy-candidate.XXXX")
python3 - "$F" "$NEW" <<'PY'
import sys
s = open(sys.argv[1]).read()
fix = '        # behind the root edge strip_prefix: keep directory redirects under the prefix\n        header >Location "^/" "/experimental/vocabulary-01/"\n'
for h in ('    handle /pronunciation-review/record* {\n', '    handle {\n'):
    i = s.index(h) + len(h)
    if s[i:i + len(fix)] == fix:
        continue                      # already applied
    assert s.count(h) == 1, h
    s = s[:i] + fix + s[i:]
open(sys.argv[2], "w").write(s)
PY
if cmp -s "$F" "$NEW"; then echo "already applied"; exit 0; fi
diff "$F" "$NEW" || true
env $XDG "$CADDY" validate --config "$NEW" --adapter caddyfile >/dev/null 2>&1 || { echo "candidate does not validate"; exit 1; }
echo "candidate validates"
[ "${1:-check}" = apply ] || exit 0
caddy_pid() {   # only a process named exactly "caddy" whose arguments name this Caddyfile
  local p
  for p in $(pgrep -u "$(id -u)" -x caddy); do
    if tr '\0' ' ' < "/proc/$p/cmdline" | grep -q -- "--config $F "; then echo "$p"; fi
  done
  return 0
}
PID=$(caddy_pid)
[ "$(echo "$PID" | wc -w)" = 1 ] || { echo "expected exactly one preview Caddy, found: $PID"; exit 1; }
echo "preview Caddy PID $PID ($(cat /proc/$PID/comm))"
B="$F.pre-redirect-fix-$(date -u +%Y%m%dT%H%M%SZ)"
cp -a "$F" "$B"; cp "$NEW" "$F"
kill -USR1 "$PID"; sleep 2
code=$(curl -sk -o /dev/null -w '%{http_code}' https://127.0.0.1:9481/student/ -u "canto:${CANTO_PW:?set CANTO_PW for the check}")
if [ "$code" != 200 ] || [ "$(caddy_pid)" != "$PID" ]; then
  echo "check failed ($code); restoring $B"; cp -a "$B" "$F"; kill -USR1 "$PID"; exit 1
fi
echo "applied; backup $B; preview Caddy PID $PID unchanged"
