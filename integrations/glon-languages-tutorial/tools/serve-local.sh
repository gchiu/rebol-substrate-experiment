#!/usr/bin/env bash
# Run a private local copy of the classroom player for tutorial capture.
#
#   serve-local.sh WORK WEB_ROOT APP_GLON
#
# WORK      new scratch folder (runtime build, certificate, empty database)
# WEB_ROOT  copy of the deployed web tree (e.g. the staging web/ folder)
# APP_GLON  copy of the deployed accounts app (app9457.glon; listens on 9455)
#
# Builds the accepted server-profile runtime (df12b5f7, -O2) from this
# repository, starts it on https://127.0.0.1:9455 with an empty database, and
# runs in the foreground.  Nothing is sent anywhere; no real student data is
# used.  There is no Caddy in front, so capture.py creates the demo account
# with TUT_TEACHER_HEADER=1, which only works against this local copy.
set -euo pipefail
WORK=$1 WEB=$2 APP=$3
RUNTIME_COMMIT=${RUNTIME_COMMIT:-df12b5f7}
REPO=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
mkdir -p "$WORK/src" "$WORK/io"
if [ ! -x "$WORK/src/glon" ]; then
  git -C "$REPO" archive "$RUNTIME_COMMIT" | tar -x -C "$WORK/src"
  make -C "$WORK/src" glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server \
    CFLAGS="-std=c17 -fwrapv -Wall -Wextra -O2" -j"$(nproc)" > "$WORK/build.log" 2>&1
fi
if [ ! -f "$WORK/server.pem" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 7 -subj /CN=localhost \
    -keyout "$WORK/key.pem" -out "$WORK/cert.pem" 2>/dev/null
  cat "$WORK/cert.pem" "$WORK/key.pem" > "$WORK/server.pem"
fi
sha256sum "$WORK/src/modules/web.glon" "$APP" "$WEB/student/app.js" "$WEB/student/cloud.js"
grep -o '__GLON_BUILD__ = "[^"]*"' "$WEB/version.js"
cd "$WORK/src"
exec ./glon --http-bridge --host-bridge native --http-cert "$WORK/server.pem" \
  --http-bind 127.0.0.1 --http-max-body 12288 --http-root "$WEB" \
  --io-root "$WORK/io" --allow-file-read --allow-file-write modules/web.glon "$APP"
