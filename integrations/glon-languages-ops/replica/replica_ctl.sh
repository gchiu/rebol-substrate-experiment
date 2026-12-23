#!/usr/bin/env bash
# GL-LANG-OPS-JAN27: start, stop or check an isolated replica built by setup_replica.sh.
#
#   replica_ctl.sh DIR start|stop|status
#
# Each process runs as a transient systemd user unit with a memory ceiling and
# a low CPU weight, so a replica under load cannot starve the live services:
# the app and each Caddy are limited (MemoryMax) and, if exceeded, only the
# replica unit is killed.
set -euo pipefail
DIR=$(cd "${1:?usage: replica_ctl.sh DIR start|stop|status}" && pwd)
. "$DIR"/replica.env
CADDY=${CADDY:-$HOME/.local/bin/caddy}
TAG=$(basename "$DIR" | tr -c 'A-Za-z0-9\n' '-')-$(echo -n "$DIR" | sha256sum | cut -c1-6)
U_APP=glon-replica-$TAG-app U_ACC=glon-replica-$TAG-acc U_EDGE=glon-replica-$TAG-edge
case ${2:?start|stop|status} in
  start)
    systemd-run --user --unit "$U_APP" --collect -p MemoryMax=${APP_MEM:-300M} -p CPUWeight=40 \
      --working-directory "$DIR/io" \
      "$DIR/rt/glon-o2" --http-bridge --host-bridge native \
      --http-cert /home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem \
      --http-bind 127.0.0.1 --http-max-body 12288 --http-root "$DIR/web" --io-root "$DIR/io" \
      --allow-file-read --allow-file-write "$DIR/rt/web.glon" "$DIR/app.glon"
    for c in acc edge; do
      u=$([ $c = acc ] && echo "$U_ACC" || echo "$U_EDGE")
      systemd-run --user --unit "$u" --collect -p MemoryMax=200M -p CPUWeight=40 \
        -E XDG_DATA_HOME="$DIR/caddy-$c/data" -E XDG_CONFIG_HOME="$DIR/caddy-$c/config" \
        "$CADDY" run --config "$DIR/caddy-$c/Caddyfile" --adapter caddyfile
    done
    for i in $(seq 1 40); do
      code=$(curl -sk -o /dev/null -w '%{http_code}' --resolve "learn.tungjung.nz:$P_EDGE:127.0.0.1" \
             "https://learn.tungjung.nz:$P_EDGE/api/session" || true)
      [ "$code" = 200 ] && { echo "replica up ($U_APP, $U_ACC, $U_EDGE)"; exit 0; }
      sleep 0.5
    done
    echo "replica did not answer /api/session" >&2; exit 1 ;;
  stop)
    for u in "$U_EDGE" "$U_ACC" "$U_APP"; do systemctl --user stop "$u" 2>/dev/null || true; done
    echo "replica stopped" ;;
  status)
    for u in "$U_APP" "$U_ACC" "$U_EDGE"; do
      printf '%s %s ' "$u" "$(systemctl --user is-active "$u" 2>/dev/null || true)"
      systemctl --user show "$u" -p MainPID -p MemoryCurrent -p NRestarts 2>/dev/null | tr '\n' ' '; echo
    done ;;
esac
