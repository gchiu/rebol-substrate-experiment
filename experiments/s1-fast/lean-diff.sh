#!/bin/sh
# The fast backend against the Lean 4 model of frozen S1 (research/formal-verification).
#   lean-diff.sh FV OUT [SEED COUNT]
# FV   research/formal-verification of branch research/glon-formal-verification, with the
#      model's runner built (cd FV/lean && lake build s1model)
# OUT  a new directory
# Three sources of programs: every s1_run of the frozen test programs, the random
# programs of the model's own differential test, and those of state_diff.  Where the
# model gives a program a meaning (HALT or an unknown opcode), all of M and the output
# must agree.  The frozen s1.c goes through the same comparison, as a control.
set -eu
FV=$(cd "$1" && pwd); mkdir -p "$2"; OUT=$(cd "$2" && pwd); SEED=${3:-1}; COUNT=${4:-5000}
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); D=$FV/diff
MODEL=$FV/lean/.lake/build/bin/s1model
CC=${CC:-cc}; cd "$ROOT"
"$ROOT/check-frozen-s1.sh"
build() {  # NAME SOURCE FLAGS...
    n=$1; s=$2; shift 2
    $CC -std=c17 -w "$@" -I"$ROOT" -o "$OUT/corpus-$n" "$s" tests.c adversarial.c claims.c "$D/wrap.c" "$D/corpus_main.c" -Wl,--wrap=s1_run
    $CC -std=c17 -w "$@" -I"$ROOT" -o "$OUT/rand-$n" "$s" "$D/wrap.c" "$D/rand_driver.c" -Wl,--wrap=s1_run
}
build frozen s1.c -O2 &
build fast-O0 "$HERE/s1_fast.c" -O0 &
build fast-O2 "$HERE/s1_fast.c" -O2 &
build fast-switch "$HERE/s1_fast.c" -O2 -DS1_FAST_SWITCH &
build fast-san "$HERE/s1_fast.c" -O1 -fsanitize=undefined,address -fno-sanitize-recover=all &
wait
$CC -std=gnu17 -fwrapv -O2 -w -I"$ROOT" -o "$OUT/state_diff" "$HERE/state_diff.c"
python3 "$D/gen_random.py" "$SEED" "$COUNT" > "$OUT/rand.img" &
"$OUT/state_diff" "$SEED" "$COUNT" images > "$OUT/edge.img" &
S1_IMG="$OUT/corpus.img" "$OUT/corpus-frozen" > /dev/null 2>&1
wait
for set in corpus rand edge; do "$MODEL" 100000 < "$OUT/$set.img" > "$OUT/$set-model.res" & done
wait
bad=0
for b in frozen fast-O0 fast-O2 fast-switch fast-san; do
    S1_IMG="$OUT/$b.img" S1_RES="$OUT/corpus-$b.res" "$OUT/corpus-$b" > /dev/null 2>&1 || bad=1
    cmp -s "$OUT/$b.img" "$OUT/corpus.img" || { echo "$b: the test programs ran other code"; bad=1; }
    echo "== $b"; python3 "$D/compare.py" "$OUT/corpus-model.res" "$OUT/corpus-$b.res" || bad=1
done
for set in rand edge; do
    echo "== $set programs, by the model"
    python3 "$D/compare.py" "$OUT/$set-model.res" --select-out "$OUT/$set-defined.img" "$OUT/$set.img"
    for b in frozen fast-O0 fast-O2 fast-switch fast-san; do
        S1_RES="$OUT/$set-$b.res" "$OUT/rand-$b" < "$OUT/$set-defined.img" > /dev/null 2>&1 || bad=1
        echo "-- $b"; python3 "$D/compare.py" "$OUT/$set-model.res" "$OUT/$set-$b.res" || bad=1
    done
done
[ $bad = 0 ] && echo "lean-diff: PASS" || { echo "lean-diff: FAIL"; exit 1; }
