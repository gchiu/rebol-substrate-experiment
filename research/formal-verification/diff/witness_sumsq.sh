#!/bin/sh
# Run the SUMSQ witness image (lean/S1/Witness.lean) on the executable model and
# on the frozen C (O0, O2, sanitizers). EMPIRICAL: complements, does not replace,
# the proof `sumsqWitness_applies`. Usage: diff/witness_sumsq.sh REPO OUT_DIR
set -eu
REPO=$1; OUT=$2
HERE=$(cd "$(dirname "$0")" && pwd)
MODEL="$HERE/../lean/.lake/build/bin/s1model"
mkdir -p "$OUT/frozen"
TAG=$(git -C "$REPO" rev-parse 's1-frozen-v1^{commit}')
[ "$TAG" = f90496c26dc45c7a387d8fc8639cd2781507d3d2 ] || { echo "s1-frozen-v1 is $TAG"; exit 2; }
for f in s1.c s1.h; do git -C "$REPO" show "s1-frozen-v1:$f" > "$OUT/frozen/$f"; done
python3 "$HERE/witness_image.py" "$HERE/../lean" > "$OUT/witness.img"
"$MODEL" < "$OUT/witness.img" > "$OUT/witness-model.res"
for b in O0 O2 san; do
    case $b in O0) fl=-O0;; O2) fl=-O2;; san) fl="-O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all";; esac
    cc -std=c17 $fl -I"$OUT/frozen" -o "$OUT/rand-$b" "$OUT/frozen/s1.c" "$HERE/wrap.c" "$HERE/rand_driver.c" -Wl,--wrap=s1_run
    S1_RES="$OUT/witness-$b.res" "$OUT/rand-$b" < "$OUT/witness.img" > "$OUT/witness-$b.log" 2>&1
    echo "-- C build $b"; python3 "$HERE/compare.py" "$OUT/witness-model.res" "$OUT/witness-$b.res"
done
echo "-- model: final IP, SP, RP and M[16383] (expected 312+1 after HALT, 16383, 24576, 25)"
grep -E "^(0|1|2|16383) " "$OUT/witness-model.res"
