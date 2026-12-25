#!/bin/sh
# build.sh OUT -- on frozen S1: OUT/glon runs the compiler in Glon; OUT/run/glon, with the loop module alone, runs what it makes
# and has the more room for it.  With FAST=1 both on ../s1-fast instead, for long tests.
# Their profile is compiler.profile: server-https with room for more names.
set -eu
[ $# = 1 ] || { sed -n '2,4s/^# //p' "$0" >&2; exit 2; }
mkdir -p "$1/glon-lib" "$1/run/glon-lib"; OUT=$(cd "$1" && pwd); H=$(cd "$(dirname "$0")" && pwd); cd "$H/../.."
bash check-frozen-s1.sh > /dev/null || { echo "S1 is not the frozen one"; exit 1; }
P=$OUT/profile; sh scripts/glon-profile.sh "$H/compiler.profile" "$P" > /dev/null
cp jupyter/prelude.glon demo/shop/binding.glon demo/shop/strings.glon demo/shop/strings-ext.glon \
    modules/file.glon modules/file-stream.glon modules/loop.glon "$OUT/glon-lib"
cp jupyter/prelude.glon demo/shop/binding.glon demo/shop/strings.glon modules/loop.glon "$OUT/run/glon-lib"
S1=$P/s1_profile.c; [ -z "${FAST:-}" ] || S1="-DS1_FROZEN_SOURCE=\"$P/s1_profile.c\" experiments/s1-fast/s1_fast.c"
CC="${CC:-cc} -std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_LOOP -include $P/glon_profile.h"; SRC="glon.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"
$CC -DGLON_MODULE_FILE $SRC glon_io_file.c glon_io_file_posix.c glon_io_file_cli.c -pthread $S1 -o "$OUT/glon"
$CC $SRC $S1 -o "$OUT/run/glon"
