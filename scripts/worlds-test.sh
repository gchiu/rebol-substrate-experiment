#!/bin/sh
# Build and run the complete local Glon Worlds acceptance/regression set.
#
#   ./scripts/worlds-test.sh
#
# Uses GLON_DEPS when present; otherwise system SQLite/curl development
# packages.  All tests use disposable directories and loopback networking.
set -eu

cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
[ -f r0_s1_runtime.c ] || { echo "worlds-test: run from the repository" >&2; exit 2; }

if [ -n "${GLON_DEPS:-}" ] || [ -f "${GLON_DEPS:-$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2}/MANIFEST" ]; then
    DEPS=${GLON_DEPS:-$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2}
    [ -f "$DEPS/MANIFEST" ] || { echo "worlds-test: missing $DEPS/MANIFEST" >&2; exit 2; }
    SC="SQLITE_CFLAGS=-I$DEPS/root/usr/include"
    SL="SQLITE_LIBS=-l:libsqlite3.so.0"
else
    SC=""
    SL=""
fi

./scripts/worlds-build.sh
./check-frozen-s1.sh

# W5.9 functional acceptance and W5.7/W5.8 regressions.  The W5.9 suite is
# included in w57-compat-test as well; run it first so a failure is obvious.
make w59-pm-test $SC $SL
make w57-m11a-test $SC $SL
make w57-m11b-test
make w58-ui-test
make w57-compat-test $SC $SL

echo "worlds-test: PASS"
