#!/bin/sh
# Verify the W5.6-PWA Caddy routing on a host with caddy + curl.
#   caddy_routes.sh PWA_ROOT [PORT] [APP_URL]
# Runs a temporary Caddy (admin off) on 127.0.0.1:PORT, proxies to the running
# Glon app (default https://127.0.0.1:8443) and checks the public routes.
# It does not touch the system Caddy or the application.
set -eu
PWA_ROOT=${1:?usage: caddy_routes.sh PWA_ROOT [PORT] [APP_URL]}
PORT=${2:-8090}
APP=${3:-https://127.0.0.1:8443}
TD=$(mktemp -d /tmp/w5.6-pwa-caddy.XXXXXX)
CPID=""
cleanup() { [ -n "$CPID" ] && kill "$CPID" 2>/dev/null || true; rm -rf "$TD"; }
trap cleanup EXIT INT TERM

fail() { echo "FAIL: $*" >&2; exit 1; }

cat > "$TD/Caddyfile" <<EOF
{
	admin off
	auto_https off
}
http://127.0.0.1:$PORT {
	@admin path /api/users*
	handle @admin {
		respond 404
	}
	handle /manifest.webmanifest {
		root * $PWA_ROOT
		file_server
		header Content-Type "application/manifest+json"
		header Cache-Control "no-cache"
	}
	handle /sw.js {
		root * $PWA_ROOT
		file_server
		header Content-Type "text/javascript; charset=utf-8"
		header Cache-Control "no-store"
	}
	handle /icons/* {
		root * $PWA_ROOT
		file_server
		header Cache-Control "public, max-age=3600"
	}
	handle {
		reverse_proxy $APP {
			header_up X-Glon-Client-IP {remote_host}
			header_up X-Forwarded-For {remote_host}
			transport http {
				tls_insecure_skip_verify
			}
		}
	}
}
EOF
caddy validate --config "$TD/Caddyfile" --adapter caddyfile >/dev/null 2>&1 || fail "caddy validate"
XDG_DATA_HOME="$TD/data" XDG_CONFIG_HOME="$TD/config" \
  caddy run --config "$TD/Caddyfile" --adapter caddyfile > "$TD/log" 2>&1 &
CPID=$!
for i in $(seq 1 50); do
    curl -s -o /dev/null "http://127.0.0.1:$PORT/manifest.webmanifest" && break
    sleep 0.1
done

check() { # path expected_code content_type_prefix
    out=$(curl -s -o "$TD/body" -D "$TD/head" -w '%{http_code}|%{content_type}' \
          "http://127.0.0.1:$PORT$1")
    code=${out%%|*}; ctype=${out#*|}
    [ "$code" = "$2" ] || fail "$1 -> $code (want $2)"
    case "$ctype" in "$3"*) ;; *) fail "$1 ctype $ctype (want $3)" ;; esac
    echo "ok $1 $code $ctype"
}

check /manifest.webmanifest 200 application/manifest+json
check /sw.js 200 text/javascript
check /icons/icon-192.png 200 image/png
check /icons/icon-512.png 200 image/png
check /icons/maskable-512.png 200 image/png
check / 200 text/html
check /api/messages 401 application/json
check /media/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa 401 application/json
check /api/users 404 ""
check /api/users/disable 404 ""

curl -s "http://127.0.0.1:$PORT/icons/icon-192.png" -o "$TD/icon"
cmp "$TD/icon" "$PWA_ROOT/icons/icon-192.png" || fail "icon bytes"
echo "ok icon bytes"

curl -s -D "$TD/h" -o /dev/null "http://127.0.0.1:$PORT/sw.js"
grep -qi '^cache-control: no-store' "$TD/h" || fail "sw cache-control"
echo "ok sw Cache-Control: no-store"

curl -s "http://127.0.0.1:$PORT/sw.js" -o "$TD/sw"
grep -q 'w5.6.1-pwa-1' "$TD/sw" || fail "worker version"
echo "ok worker version"

echo "CADDY_ROUTES_OK"
