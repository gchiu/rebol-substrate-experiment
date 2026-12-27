#!/bin/sh
# build-all.sh SOURCE OUT -- everything that belongs to building Glon, from a source tree, with or without Git history: only sh, make, a C compiler and the
# usual tools.  No Python, no Lean, no network.  SOURCE is read; what is made is in OUT, which must not exist yet.
#
#   s1  glon  glon-modules        S1 and the command line, also with the file, http, sqlite, sec, task and loop modules
#   translator/                   the S1-to-C translator, made by itself from frozen S1 (bootstrap.sh)
#   evaluators/                   Glon's evaluator as C, for the default build and every profile
#   native/                       each program of s1-aot/recipes, and the translator, as native code (aot.sh); native/alone: one more, made without a translator at hand
#   compiler/                     the Glon-to-masm compiler and the program that runs what it makes (build.sh)
#   modules/                      the compiler's programs/: compiled, as modules, and packed
#
# Then what was made is run: each program of the compiler four ways, evaluated, compiled, as a module and packed, must say the same.
# OUT/made lists every file that must be there, with the SHA-256 of those that are the same on every computer.  Exits 0 only if it is as `expected` says.
set -u
[ $# = 2 ] && [ -f "$1/s1.c" ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
S=$(cd "$1" && pwd); [ ! -e "$2" ] || { echo "$2 exists already" >&2; exit 2; }
mkdir -p "$2/log"; OUT=$(cd "$2" && pwd); M=experiments/glon-to-masm; : > "$OUT/failed"
unset GLON S1_AOT_TRANSLATE REFERENCE FAST 2> /dev/null
fail() { echo "FAILED: $*"; echo "$*" >> "$OUT/failed"; }
# step NAME COMMAND...: in the background, its output in log/NAME
step() { n=$1; shift; { if "$@" > "$OUT/log/$n" 2>&1; then echo "made: $n"; else fail "$n: $(tail -1 "$OUT/log/$n")"; fi; } & }
for t in tree tree-modules; do mkdir "$OUT/$t"; (cd "$S" && tar -cf - --exclude=./.git .) | tar -xf - -C "$OUT/$t" || fail "copy of the sources"; done
T=$OUT/tree; cd "$T" || exit 1

command_line() { (cd "$1" && shift && make s1 "$@" && make glon "$@"); }
plain() { bash check-frozen-s1.sh && command_line "$T" && cp glon s1 "$OUT/" && mkdir -p "$OUT/glon-lib" && cp glon-lib/* "$OUT/glon-lib/"; }
with_modules() { command_line "$OUT/tree-modules" MODULES=file,http,sqlite,sec,task,loop MEM_PROFILE=server-https && mkdir "$OUT/with-modules" && cp -R "$OUT/tree-modules/glon" "$OUT/tree-modules/glon-lib" "$OUT/with-modules/"; }
step glon plain
step glon-modules with_modules
step compiler sh "$M/build.sh" "$OUT/compiler"
step translator sh experiments/s1-aot-glon/bootstrap.sh "$OUT/translator"
wait

RECIPES="experiments/s1-aot/recipes/*.aot experiments/s1-aot-glon/translator.aot"
native() { for r in "$@"; do f=$(ls $RECIPES | grep "/$r\.aot\$"); sh experiments/s1-aot/aot.sh build "$f" "$OUT/native/$r" && sh experiments/s1-aot/aot.sh check "$f" "$OUT/native/$r" || return 1; done; }
use() { GLON=$OUT/translator/translate-glon; export GLON; "$@"; }                                         # the translator just made
mkdir "$OUT/native"
step evaluators use sh experiments/s1-aot/evaluators.sh "$OUT/evaluators"
step native-1 use native fib glon json
step native-2 use native kaka patrol traffic translator
step native-alone sh experiments/s1-aot/aot.sh build experiments/s1-aot/recipes/patrol.aot "$OUT/native/alone"

RUN=$OUT/compiler/run/glon; N=$M/modules
# the numbers that a program prints, or what stopped it
said() { to=$1; shift; "$RUN" "$@" > "$to.all" 2>&1; rc=$?; grep -E '^-?[0-9]+$|SIN!|halted' "$to.all" > "$to"; [ $rc = 0 ] || echo "exit $rc" >> "$to"; }
program() {
    p=$1; answer=${2#* = }; call=${2% = *}; d=$OUT/modules/$p; mkdir -p "$d"; GLON=$OUT/compiler/glon; export GLON; src=$M/programs/$p.glon
    sh "$M/glon-to-masm" "$src" "$d/$p.masm" && sh "$N/image" "$RUN" "$d/$p.masm" "$d/$p.module" && sh "$N/pack" "$RUN" "$d" "$src" "$d/$p.masm" "$d/$p.module" || return 1
    # the packed text as a source: a string there has at most 512 bytes
    { echo '['; echo 'packed: ""'; tr '\n' ' ' < "$d/$p.packed" | fold -w 480 | sed "s/.*/set 'packed s\/+ packed \"&\"/"; echo; echo 'none'; echo ']'; } > "$d/text.glon"
    echo '[ g2m/slots 3 6144 g2m/load packed none ]' > "$d/load.glon"; echo "[ print $call none ]" > "$d/call.glon"; echo "$answer" > "$d/answer"
    # the last cell of a function's record is where it goes back to: 0 until compiled code was entered
    { echo '[ entered: 0'; sed -n 's/^\([^ ]*\)\.entry: g2m\/entry [^ ]* \([0-9]*\) \[\([^]]*\)\].*/\1 \2 \3/p' "$d/$p.masm" | while read -r n size kinds; do
        set -- $kinds; echo "either g2m/number-at + $((4 + $# + size)) g2m/at $n.entry [ entered: 1 ] [ none ]"; done; echo 'print either entered [ 7777 ] [ -7777 ] none ]'; } > "$d/entered.glon"
    { echo "$answer"; echo 7777; } > "$d/both"
    said "$d/evaluated" "$src" "$d/call.glon"
    said "$d/compiled" "$src" "$M/support.glon" "$M/link.glon" "$d/$p.masm" "$d/call.glon" "$d/entered.glon"
    said "$d/as-module" "$M/support.glon" "$M/link.glon" "$N/arena.glon" "$N/modules.glon" "$src" "$d/$p.module" "$d/call.glon" "$d/entered.glon"
    said "$d/as-packed" "$M/support.glon" "$M/link.glon" "$N/arena.glon" "$N/modules.glon" "$d/words.glon" "$N/unpack.glon" "$src" "$d/text.glon" "$d/load.glon" "$d/call.glon" "$d/entered.glon"
    cmp "$d/evaluated" "$d/answer" || { echo "$p, evaluated: $(tail -1 "$d/evaluated"), not $answer"; return 1; }
    for w in compiled as-module as-packed; do cmp "$d/both" "$d/$w" || { echo "$p, $w: $(tail -2 "$d/$w" | tr '\n' ' '), not $answer and 7777"; return 1; }; done
    echo "$p: $answer four ways, three of them in compiled code"
}
calls=experiments/selfhost/calls
[ "$(cut -d' ' -f1 $calls | sort)" = "$(cd $M/programs && ls *.glon | sed 's/\.glon$//' | sort)" ] || fail "calls does not have the programs of $M/programs"
while read -r p call; do step "program-$p" program "$p" "$call"; done < $calls
# the command line runs a program, with and without modules
echo '[ print + 40 2 none ]' > "$OUT/two.glon"
runs() { "$1" "$OUT/two.glon" > "$OUT/log/said-$2" 2>&1; [ "$(head -1 "$OUT/log/said-$2")" = 42 ]; }
step run-glon runs "$OUT/glon" plain
step run-glon-modules runs "$OUT/with-modules/glon" modules
wait
step run-native-glon runs "$OUT/native/glon/glon" native
wait

# ---- is everything there?
hash() { if command -v sha256sum > /dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -c1-64; }
{
    for f in s1 glon with-modules/glon compiler/glon compiler/run/glon translator/translate-glon native/alone/patrol $(for r in $RECIPES; do echo "native/$(basename "$r" .aot)/$(awk '$1 == "program" { print $2 }' "$r")"; done); do [ -x "$OUT/$f" ] && [ -s "$OUT/$f" ] && echo "program $f" || echo "MISSING $f"; done
    for f in translator/first.h translator/second.h native/alone/blocks.h $(for r in $RECIPES; do echo "native/$(basename "$r" .aot)/blocks.h"; done) evaluators/default.h $(cd profiles && ls *.profile | sed 's/\(.*\)\.profile$/evaluators\/\1.h/') \
        $(cut -d' ' -f1 $calls | while read -r p; do echo modules/$p/$p.masm modules/$p/$p.module modules/$p/$p.packed modules/$p/words.glon; done); do [ -s "$OUT/$f" ] && echo "$(hash "$OUT/$f") $f" || echo "MISSING $f"; done
} > "$OUT/made"
grep '^MISSING' "$OUT/made" && fail "$(grep -c '^MISSING' "$OUT/made") files are missing"
diff experiments/selfhost/expected "$OUT/made" > "$OUT/changes" || { fail "not what expected says: $(grep -c '^>' "$OUT/changes") lines differ, in $OUT/changes.  If the sources were changed on purpose, OUT/made is the new one"; }
if [ -s "$OUT/failed" ]; then echo "$(wc -l < "$OUT/failed") failed"; exit 1; fi
echo "all made: $(grep -c '^program' "$OUT/made") programs, $(grep -vc '^program' "$OUT/made") generated files as expected"
