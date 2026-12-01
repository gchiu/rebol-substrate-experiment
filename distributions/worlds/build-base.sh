#!/bin/sh
# distributions/worlds/build-base.sh -- build the Glon Worlds development
# base (server-https profile) from the repository root.
#
#   sh distributions/worlds/build-base.sh                 MODULES=task,loop
#   sh distributions/worlds/build-base.sh file,http,task,loop
#
# Pinned dependencies (GPK-1 R0, recorded in their MANIFEST): the Debian 13
# libsqlite3-dev / libcurl4-openssl-dev headers unpacked under GLON_DEPS, and
# the system packages libssl-dev 3.5.9-1~deb13u1 (MODULES=http),
# libsqlite3-0 and libcurl4t64.  The SQLite flags only feed the build's
# dependency probe (make server-deps-check); no module of this base links
# SQLite or curl.  No temporary path is used.
set -eu
GLON_DEPS=${GLON_DEPS:-$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2}
if [ ! -f "$GLON_DEPS/MANIFEST" ]; then
    echo "build-base: pinned dependency tree not found: $GLON_DEPS (set GLON_DEPS)" >&2
    exit 2
fi
[ -f r0_s1_runtime.c ] || { echo "build-base: run from the repository root" >&2; exit 2; }
MODS=${1:-task,loop}
./check-frozen-s1.sh
make glon MODULES="$MODS" MEM_PROFILE=server-https \
    SQLITE_CFLAGS="-I$GLON_DEPS/root/usr/include" SQLITE_LIBS="-l:libsqlite3.so.0"
echo "build-base: built ./glon (MODULES=$MODS, MEM_PROFILE=server-https); libraries in ./glon-lib"
sed -n 's/^/build-base: /p' .glon-config
