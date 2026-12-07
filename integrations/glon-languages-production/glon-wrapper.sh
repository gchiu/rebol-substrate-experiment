#!/bin/bash
# Production wrapper: supervise the accounts backend (loopback 8446) and the
# TLS/header-stripping Caddy proxy (loopback 8443).  The systemd unit keeps its
# original ExecStart; rollback restores the original binary and server.glon.
set -e
APP=/home/graham/glon-languages
cd "$APP/private"
"$APP/bin/glon.real" \
  --http-bridge --host-bridge native --http-threads 32 --http-max-requests 100000 \
  --http-cert "$APP/data/combined.pem" \
  --http-root "$APP/web" --http-bind 127.0.0.1 --http-max-body 65536 --http-keep-alive \
  --io-root "$APP/private" --allow-file-read --allow-file-write \
  "$APP/bin/glon-lib/web.glon" "$APP/accounts.glon" \
  >"$APP/private/app.log" 2>&1 &
APP_PID=$!
i=0
while [ "$i" -lt 50 ]; do
  code=$(curl -sk -o /dev/null -w '%{http_code}' https://127.0.0.1:8446/status 2>/dev/null || true)
  [ "$code" = "200" ] && break
  kill -0 "$APP_PID" 2>/dev/null || { echo "accounts backend exited" >&2; exit 1; }
  i=$((i+1)); sleep 0.2
done
[ "$code" = "200" ] || { echo "accounts backend did not become ready" >&2; kill "$APP_PID" 2>/dev/null; exit 1; }
env XDG_DATA_HOME="$APP/private/caddy/data" XDG_CONFIG_HOME="$APP/private/caddy/config" \
  /home/graham/.local/bin/caddy run --config "$APP/private/proxy.Caddyfile" --adapter caddyfile &
CADDY_PID=$!
trap 'kill "$APP_PID" "$CADDY_PID" 2>/dev/null; wait "$APP_PID" "$CADDY_PID" 2>/dev/null; exit 0' TERM INT
while kill -0 "$APP_PID" 2>/dev/null && kill -0 "$CADDY_PID" 2>/dev/null; do sleep 2; done
kill "$APP_PID" "$CADDY_PID" 2>/dev/null
exit 1
