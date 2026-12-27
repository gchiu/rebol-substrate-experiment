#!/bin/sh
# check-id.sh OUT WORK -- the rule for a translation's name, on what build-all.sh made in OUT.  WORK must not exist.
#
# The rule: line 3 is  #define S1_AOT_ID "NAME"  where NAME is the first 16 hexadecimal digits of the SHA-256 of the file's exact bytes without those 16 digits.
# So the name says that the file is whole.  It does not say that it is what the sources give now: aot.sh check says that, by making it again.
#
#   1. each translation in OUT has the name that sed and sha256sum give, and no two different ones have the same
#   2. a file that was changed is not taken: one byte, Windows line ends, no last line end, a line more, a cut, another name, no name
#   3. the same image translated again, elsewhere, has the same name; an image with one cell changed has another
#   4. aot.sh check says "current", and after a change to a source STALE
# With PYTHON=python3: translate.py gives the same name too, for the same images.
set -u
[ $# = 2 ] && [ -d "$1/native" ] && [ ! -e "$2" ] || { sed -n '2p' "$0" >&2; exit 2; }
mkdir "$2" || exit 1; OUT=$(cd "$1" && pwd); W=$(cd "$2" && pwd); R=$(cd "$(dirname "$0")/../.." && pwd); CC1=cc; bad=0; . "$R/experiments/s1-aot/translator.sh"
unset S1_AOT_TRANSLATE; GLON=$OUT/translator/translate-glon; export GLON
is() { if [ "$2" = "$3" ]; then echo "ok   $1${4:+: $4}"; else echo "BAD  $1: $2, not $3"; bad=1; fi; }
whole() { if named "$1"; then echo whole; else echo refused; fi; }
n=0; for f in "$OUT"/native/*/blocks.h "$OUT"/evaluators/*.h "$OUT"/translator/first.h; do
    want=$(sed '3s/"[0-9a-f]\{16\}"$/""/' "$f" | sha256sum | cut -c1-16); is "the name of ${f#$OUT/}" "$(name_in "$f")" "$want" "$want"; is "  taken as" "$(whole "$f")" whole; sha256sum "$f" | cut -c1-64 >> "$W/hashes"; name_in "$f" >> "$W/names"; n=$((n + 1)); done
is "$n files: as many different names as different files" "$(sort -u "$W/names" | wc -l)" "$(sort -u "$W/hashes" | wc -l)"
f=$OUT/native/fib/blocks.h; size=$(wc -c < "$f")
change() { "$@" < "$f" > "$W/changed.h"; if cmp -s "$f" "$W/changed.h"; then echo same; else whole "$W/changed.h"; fi; }
is "one byte changed" "$(change sed '$s/.$/ /')" refused
is "Windows line ends" "$(change awk '{ printf "%s\r\n", $0 }')" refused
is "without its last byte" "$(change head -c $((size - 1)))" refused
is "half of it" "$(change head -c $((size / 2)))" refused
is "one line more" "$(change sed '$a /* */')" refused
is "another name" "$(change sed '3s/"[0-9a-f]*"/"0123456789abcdef"/')" refused
is "no name" "$(change sed 3d)" refused
# an image: numbers, one on a line or more; the last number that is there is one cell of the code
E=$OUT/evaluators/work/default.txt; translate "$W/again.h" --evaluator "$E" > /dev/null; is "translated again: the name" "$(name_in "$W/again.h")" "$(name_in "$OUT/evaluators/default.h")"; is "  every byte" "$(cmp "$W/again.h" "$OUT/evaluators/default.h" && echo same)" same
cp "$E" "$W/other.txt"; sed -i '$s/[0-9]\([^0-9]*\)$/7\1/' "$W/other.txt"; cmp -s "$E" "$W/other.txt" && sed -i '$s/[0-9]\([^0-9]*\)$/8\1/' "$W/other.txt"
translate "$W/other.h" --evaluator "$W/other.txt" > /dev/null; is "one cell of the image changed" "$([ "$(name_in "$W/other.h")" != "$(name_in "$W/again.h")" ] && whole "$W/other.h")" whole "another name, $(name_in "$W/other.h")"
if [ -n "${PYTHON:-}" ]; then for k in default:again other:other; do t=$E; [ $k = default:again ] || t=$W/other.txt; $PYTHON "$R/experiments/s1-aot/translate.py" "$W/python.h" --evaluator "$t" > /dev/null; is "translate.py, ${k%:*}" "$(name_in "$W/python.h")" "$(name_in "$W/${k#*:}.h")"; done; fi
mkdir "$W/tree"; (cd "$R" && tar -cf - --exclude=./.git .) | tar -xf - -C "$W/tree"; cp -R "$OUT/native/fib" "$W/fib"; A=experiments/s1-aot
check() { (cd "$W/tree" && sh $A/aot.sh check $A/recipes/fib.aot "$W/fib") > "$W/said" 2>&1; rc=$?; echo "$rc $(grep -o '^current\|^STALE' "$W/said" | head -1)"; }
is "aot.sh check, as built" "$(check)" "0 current"
printf '\n/* a comment */\n' >> "$W/tree/r0_s1_runtime.c"; is "aot.sh check, a comment added to the runtime" "$(check)" "0 current"
sed -i '0,/asm_lit(0); e_setc(GC_T6);/s//asm_lit(0); asm_drop_none(); e_setc(GC_T6);/' "$W/tree/r0_s1_runtime.c"; sed -i '0,/^static void emit_alloc(void) {/s//static void asm_drop_none(void) { asm_lit(0); asm_host(HOST_ADD); }\n&/' "$W/tree/r0_s1_runtime.c"
is "aot.sh check, two instructions more in the allocator" "$(check)" "1 STALE" "$(head -1 "$W/said")"
[ $bad = 0 ] && echo "all as the rule says"; exit $bad
