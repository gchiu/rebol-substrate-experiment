#!/bin/sh
# bootstrap.sh OUT -- the Glon translator, from its sources, without translate.py being run and without the fast
# interpreter: only a C compiler, frozen S1 and Glon.
#   1. frozen S1 runs Glon, which loads the translator; the code region it then has is the image to translate
#   2. frozen S1 runs the translator on that image                    OUT/first.h
#   3. the C compiler makes a native translator of it                 OUT/translate-glon
#   4. the native translator translates the same image                 OUT/second.h, must equal first.h
#   5. a native translator of that                                    must equal the first one
# Then, if there is a python3 (or $PYTHON), that translate.py gives the same file, but for the name (reference.py).
set -eu
[ $# = 1 ] || { sed -n '2,9s/^# //p' "$0" >&2; exit 2; }
full() { cd "$1" && { pwd -W 2> /dev/null || pwd; }; }         # -W: D:/... in Git Bash, as Windows programs need it
mkdir -p "$1/again"; OUT=$(full "$1"); H=$(full "$(dirname "$0")"); A=$H/../s1-aot; cd "$H/../.."
bash check-frozen-s1.sh > /dev/null || { echo "S1 is not the frozen one"; exit 1; }
CC=${CC:-cc}; F="-std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_FILE -DGLON_MODULE_LOOP"
case $(uname -s) in
MINGW*|MSYS*) IO="glon_io_file_windows.c glon_io_file_cli_windows.c -s"; X=.exe     # -s: a .pdb would be named inside
    # the linker writes the time into bytes 129 to 132; nothing else may differ
    same() { [ "$(wc -c < "$1")" = "$(wc -c < "$2")" ] && [ -z "$(cmp -l "$1" "$2" | awk '$1 < 129 || $1 > 132')" ]; } ;;
*) IO="glon_io_file_posix.c glon_io_file_cli.c -pthread"; X=
    same() { cmp "$1" "$2"; } ;;
esac
P=$OUT/profile; sh scripts/glon-profile.sh profiles/server-https.profile "$P" > /dev/null
rm -rf "$OUT/glon-lib" "$OUT/again"; mkdir "$OUT/glon-lib" "$OUT/again"
cp jupyter/prelude.glon demo/shop/binding.glon demo/shop/strings.glon demo/shop/strings-ext.glon \
    modules/file.glon modules/file-stream.glon modules/loop.glon "$OUT/glon-lib"
RT="r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"; IN="-include $P/glon_profile.h"
HOST="glon.c $RT glon_io_file.c $IO"
S="-DS1_FROZEN_SOURCE=\"$P/s1_profile.c\""
S1_DUMP=$OUT/dumped; export S1_DUMP
$CC $F $IN "$A/evaluator.c" $RT "$S" "$H/frozen_dump.c" -o "$OUT/evaluator$X"; "$OUT/evaluator$X"; mv "$OUT/dumped" "$OUT/evaluator.txt"
$CC $F $IN $HOST "$S" "$H/frozen_dump.c" -o "$OUT/frozen-dump$X"
"$OUT/frozen-dump$X" "$H/cells.glon" "$H/text.glon" "$H/blocks.glon" "$H/write.glon" "$H/translate.glon"; mv "$OUT/dumped" "$OUT/translator.txt"
unset S1_DUMP
$CC $F $IN $HOST "$P/s1_profile.c" -o "$OUT/translate-frozen$X"
native() { $CC $F $IN $HOST "$S" "-DS1_AOT_BLOCKS=\"$1\"" "$A/s1_aot.c" -o "$2"; }
run() { GLON=$1 "$H/translate-glon" "$2" --evaluator "$OUT/evaluator.txt" "translator=$OUT/translator.txt"; }
echo "frozen S1:  $(run "$OUT/translate-frozen$X" "$OUT/first.h")"
native "$OUT/first.h" "$OUT/translate-glon$X"
S1_AOT_REPORT=1 S1_AOT_LOG=$OUT/report run "$OUT/translate-glon$X" "$OUT/second.h" > "$OUT/said"
echo "native:     $(cat "$OUT/said")"; head -1 "$OUT/report"
cmp "$OUT/first.h" "$OUT/second.h"
native "$OUT/second.h" "$OUT/again/translate-glon$X"; same "$OUT/translate-glon$X" "$OUT/again/translate-glon$X"
echo "the native translator made itself again, byte for byte${X:+, but for the time in its header}"
name=$(sed -n 's/^#define S1_AOT_ID "\(.*\)"$/\1/p' "$OUT/first.h")
[ "$(sed 's/^\(#define S1_AOT_ID "\).*"$/\1"/' "$OUT/first.h" | sha256sum | cut -c1-16)" = "$name" ] || { echo "$name is not its content's name"; exit 1; }
echo "sha256sum gives the same name"
PY=${PYTHON:-python3}
if "$PY" -c "" 2> /dev/null; then
    "$PY" "$H/reference.py" "$OUT/python.h" --evaluator "$OUT/evaluator.txt" "translator=$OUT/translator.txt" > /dev/null
    cmp "$OUT/first.h" "$OUT/python.h"; echo "translate.py gives the same file"
fi
