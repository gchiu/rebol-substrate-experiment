#!/bin/sh
# build.sh OUT -- the programs that run the compiler in Glon and what it makes, on frozen S1: OUT/glon.
# Their profile is compiler.profile: server-https with room for more names.
set -eu
[ $# = 1 ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
mkdir -p "$1/glon-lib"; OUT=$(cd "$1" && pwd); H=$(cd "$(dirname "$0")" && pwd); cd "$H/../.."
bash check-frozen-s1.sh > /dev/null || { echo "S1 is not the frozen one"; exit 1; }
P=$OUT/profile; sh scripts/glon-profile.sh "$H/compiler.profile" "$P" > /dev/null
cp jupyter/prelude.glon demo/shop/binding.glon demo/shop/strings.glon demo/shop/strings-ext.glon \
    modules/file.glon modules/file-stream.glon modules/loop.glon "$OUT/glon-lib"
${CC:-cc} -std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_FILE -DGLON_MODULE_LOOP -include "$P/glon_profile.h" glon.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c \
    glon_io_file.c glon_io_file_posix.c glon_io_file_cli.c -pthread "$P/s1_profile.c" -o "$OUT/glon"
