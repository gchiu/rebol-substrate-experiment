#!/bin/sh
# GL-FV1 differential test: the Lean model of S1 against the FROZEN s1.c.
# Usage: diff/run.sh REPO OUT_DIR [SEED COUNT]
#   REPO     a clone of the repository (the frozen files are taken from tag s1-frozen-v1)
#   OUT_DIR  a new or empty directory for builds and results
# Needs: cc (C17), python3, and the model runner built by `lake build` in lean/.
# This is EMPIRICAL evidence about the compiled C program; it proves nothing.
set -eu
REPO=$1; OUT=$2; SEED=${3:-1}; COUNT=${4:-20000}
HERE=$(cd "$(dirname "$0")" && pwd)
MODEL="$HERE/../lean/.lake/build/bin/s1model"
[ -x "$MODEL" ] || { echo "build the model runner first: (cd lean && lake build)"; exit 2; }
mkdir -p "$OUT/frozen"
TAG=$(git -C "$REPO" rev-parse 's1-frozen-v1^{commit}')
[ "$TAG" = f90496c26dc45c7a387d8fc8639cd2781507d3d2 ] || { echo "s1-frozen-v1 is $TAG"; exit 2; }
for f in s1.c s1.h tests.c adversarial.c claims.c; do
    git -C "$REPO" show "s1-frozen-v1:$f" > "$OUT/frozen/$f"
done
( cd "$OUT/frozen" && sha256sum s1.c s1.h tests.c adversarial.c claims.c ) > "$OUT/frozen.sha256"

build() {  # name flags...
    name=$1; shift
    cc -std=c17 "$@" -I"$OUT/frozen" -o "$OUT/corpus-$name" \
        "$OUT/frozen/s1.c" "$OUT/frozen/tests.c" "$OUT/frozen/adversarial.c" "$OUT/frozen/claims.c" \
        "$HERE/wrap.c" "$HERE/corpus_main.c" -Wl,--wrap=s1_run
    cc -std=c17 "$@" -I"$OUT/frozen" -o "$OUT/rand-$name" \
        "$OUT/frozen/s1.c" "$HERE/wrap.c" "$HERE/rand_driver.c" -Wl,--wrap=s1_run
}
build O0 -O0
build O2 -O2
build san -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all
# for ub_probe.py: the same sanitizer build without wrap.c, so reports reach stderr
cc -std=c17 -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all -I"$OUT/frozen" \
    -o "$OUT/probe-san" "$OUT/frozen/s1.c" "$HERE/rand_driver.c" "$HERE/nowrap.c"

echo "== encodings: the frozen assembler's output against the Lean code lists"
cc -std=c17 -O0 -I"$OUT/frozen" -o "$OUT/encodings" "$HERE/encodings.c" "$OUT/frozen/s1.c"
"$OUT/encodings" > "$OUT/encodings.out"
python3 "$HERE/check_encodings.py" "$OUT/encodings.out" "$HERE/../lean"

echo "== corpus: the frozen tests.c, adversarial.c, claims.c programs"
for b in O0 O2 san; do
    S1_IMG="$OUT/corpus.img" S1_RES="$OUT/corpus-$b.res" "$OUT/corpus-$b" > "$OUT/corpus-$b.log" 2>&1 \
        || { echo "corpus-$b exited $?"; tail -3 "$OUT/corpus-$b.log"; }
    tail -1 "$OUT/corpus-$b.log"
done
"$MODEL" < "$OUT/corpus.img" > "$OUT/corpus-model.res"
for b in O0 O2 san; do
    echo "-- C build $b"; python3 "$HERE/compare.py" "$OUT/corpus-model.res" "$OUT/corpus-$b.res" || true
done

echo "== random: seed $SEED, $COUNT programs"
python3 "$HERE/gen_random.py" "$SEED" "$COUNT" > "$OUT/rand.img"
"$MODEL" 100000 < "$OUT/rand.img" > "$OUT/rand-model.res"
python3 "$HERE/compare.py" "$OUT/rand-model.res" --select-out "$OUT/rand-defined.img" "$OUT/rand.img"
for b in O0 O2 san; do
    S1_RES="$OUT/rand-$b.res" "$OUT/rand-$b" < "$OUT/rand-defined.img" > "$OUT/rand-$b.log" 2>&1 \
        || { echo "rand-$b exited $?"; tail -3 "$OUT/rand-$b.log"; }
    echo "-- C build $b"; python3 "$HERE/compare.py" "$OUT/rand-model.res" "$OUT/rand-$b.res" || true
done

echo "== model faults run on the sanitizer build (one process per program)"
python3 "$HERE/ub_probe.py" "$OUT/rand-model.res" "$OUT/rand.img" "$OUT/probe-san" 200
