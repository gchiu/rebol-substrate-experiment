#!/bin/sh
# Build the complete Glon Worlds application from a clean checkout.
#
#   ./scripts/worlds-build.sh
#
# Optional environment:
#   GLON_DEPS=/path/to/unpacked/curl+sqlite/headers
#   WORLDS_MODULES=file,http,sqlite,sec,task,preview
#   WORLDS_PROFILE=server-https
#
# With system development packages installed, GLON_DEPS may be omitted.
set -eu

cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
[ -f r0_s1_runtime.c ] || { echo "worlds-build: run from the repository" >&2; exit 2; }

MODS=${WORLDS_MODULES:-file,http,sqlite,sec,task,preview}
PROFILE=${WORLDS_PROFILE:-server-https}
CFLAGS_EXTRA=""
LIBS_EXTRA=""

if [ -n "${GLON_DEPS:-}" ] || [ -f "${GLON_DEPS:-$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2}/MANIFEST" ]; then
    DEPS=${GLON_DEPS:-$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2}
    [ -f "$DEPS/MANIFEST" ] || { echo "worlds-build: missing $DEPS/MANIFEST" >&2; exit 2; }
    CFLAGS_EXTRA="SQLITE_CFLAGS=-I$DEPS/root/usr/include CURL_CFLAGS=-I$DEPS/root/usr/include/x86_64-linux-gnu"
    LIBS_EXTRA="SQLITE_LIBS=-l:libsqlite3.so.0 CURL_LIBS=-l:libcurl.so.4"
    echo "worlds-build: using pinned headers from $DEPS"
else
    echo "worlds-build: GLON_DEPS not set; using system SQLite/curl development packages"
fi

./check-frozen-s1.sh
# The explicit variables are passed as make arguments, not evaluated by shell.
make glon MODULES="$MODS" MEM_PROFILE="$PROFILE" \
    $CFLAGS_EXTRA $LIBS_EXTRA

test -x ./glon
test -d ./glon-lib
printf 'worlds-build: binary %s\n' "$(sha256sum ./glon | awk '{print $1}')"
printf 'worlds-build: config %s\n' "$(cat .glon-config 2>/dev/null || true)"
