#!/bin/sh
# bootstrap.sh OUT -- the Glon translator, from its sources, without translate.py being run and without the fast
# interpreter: only a C compiler, frozen S1 and Glon.
#   1. frozen S1 runs Glon, which loads the translator; the code region it then has is the image to translate
#   2. frozen S1 runs the translator on that image                    OUT/first.h
#   3. the C compiler makes a native translator of it                 OUT/translate-glon
#   4. the native translator translates the same image                 OUT/second.h, must equal first.h
#   5. a native translator of that                                    must equal the first one
# Then, if there is a python3, that translate.py gives the same file.
set -eu
[ $# = 1 ] || { sed -n '2,9s/^# //p' "$0" >&2; exit 2; }
mkdir -p "$1"; OUT=$(cd "$1" && pwd); H=$(cd "$(dirname "$0")" && pwd); A=$H/../s1-aot; cd "$H/../.."
bash check-frozen-s1.sh > /dev/null || { echo "S1 is not the frozen one"; exit 1; }
CC=${CC:-cc}; F="-std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_FILE -DGLON_MODULE_LOOP -pthread"
P=$OUT/profile; sh scripts/glon-profile.sh profiles/server-https.profile "$P" > /dev/null
make -s glon-lib/prelude.glon glon-lib/binding.glon glon-lib/strings.glon glon-lib/strings-ext.glon \
    glon-lib/file.glon glon-lib/file-stream.glon glon-lib/loop.glon
rm -rf "$OUT/glon-lib"; cp -R glon-lib "$OUT/glon-lib"
RT="r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"; IN="-include $P/glon_profile.h"
HOST="glon.c $RT glon_io_file.c glon_io_file_posix.c glon_io_file_cli.c"
S="-DS1_FROZEN_SOURCE=\"$P/s1_profile.c\""
S1_DUMP=$OUT/dumped; export S1_DUMP
$CC $F $IN "$A/evaluator.c" $RT "$S" "$H/frozen_dump.c" -o "$OUT/evaluator"; "$OUT/evaluator"; mv "$OUT/dumped" "$OUT/evaluator.txt"
$CC $F $IN $HOST "$S" "$H/frozen_dump.c" -o "$OUT/frozen-dump"
"$OUT/frozen-dump" "$H/cells.glon" "$H/text.glon" "$H/blocks.glon" "$H/write.glon" "$H/translate.glon"; mv "$OUT/dumped" "$OUT/translator.txt"
unset S1_DUMP
$CC $F $IN $HOST "$P/s1_profile.c" -o "$OUT/translate-frozen"
native() { $CC $F $IN $HOST "$S" "-DS1_AOT_BLOCKS=\"$1\"" "$A/s1_aot.c" -o "$2"; }
run() { GLON=$1 "$H/translate-glon" "$2" --evaluator "$OUT/evaluator.txt" "translator=$OUT/translator.txt"; }
echo "frozen S1:  $(run "$OUT/translate-frozen" "$OUT/first.h")"
native "$OUT/first.h" "$OUT/translate-glon"
S1_AOT_REPORT=1 S1_AOT_LOG=$OUT/report run "$OUT/translate-glon" "$OUT/second.h" > "$OUT/said"
echo "native:     $(cat "$OUT/said")"; head -1 "$OUT/report"
cmp "$OUT/first.h" "$OUT/second.h"
native "$OUT/second.h" "$OUT/translate-glon-2"; cmp "$OUT/translate-glon" "$OUT/translate-glon-2"
echo "the native translator made itself again, byte for byte"
if command -v python3 > /dev/null; then
    python3 "$A/translate.py" "$OUT/python.h" --evaluator "$OUT/evaluator.txt" "translator=$OUT/translator.txt" > /dev/null
    cmp "$OUT/first.h" "$OUT/python.h"; echo "translate.py gives the same file"
fi
