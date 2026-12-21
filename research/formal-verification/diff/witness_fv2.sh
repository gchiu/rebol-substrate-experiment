#!/bin/sh
# Run the GL-FV2 Phase 1-2 witness images (lean/S1/Witness2.lean) on the
# executable model and on the frozen C (O0, O2, sanitizers). EMPIRICAL:
# complements, does not replace, the proofs. Image 3 (ABS of the most negative
# value) is undefined behaviour in C: there the model's fault is reported and
# the sanitizer build's diagnosis is shown; O0/O2 results are not compared.
# Usage: diff/witness_fv2.sh REPO OUT_DIR   (after lake build in lean/)
set -eu
REPO=$1; OUT=$2
HERE=$(cd "$(dirname "$0")" && pwd)
LEAN_DIR="$HERE/../lean"
MODEL="$LEAN_DIR/.lake/build/bin/s1model"
mkdir -p "$OUT/frozen"
TAG=$(git -C "$REPO" rev-parse 's1-frozen-v1^{commit}')
[ "$TAG" = f90496c26dc45c7a387d8fc8639cd2781507d3d2 ] || { echo "s1-frozen-v1 is $TAG"; exit 2; }
for f in s1.c s1.h; do git -C "$REPO" show "s1-frozen-v1:$f" > "$OUT/frozen/$f"; done
(cd "$LEAN_DIR" && LEAN_PATH=.lake/build/lib/lean lean "$HERE/WitnessDump.lean") > "$OUT/dump.txt"
python3 "$HERE/witness_fv2.py" "$OUT/dump.txt" > "$OUT/witness.img"
"$MODEL" < "$OUT/witness.img" > "$OUT/witness-model.res"
echo "-- model results (id status steps), then output and the result cells"
grep -E "^R |^O " "$OUT/witness-model.res"
for b in O0 O2 san; do
    case $b in O0) fl=-O0;; O2) fl=-O2;; san) fl="-O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all";; esac
    cc -std=c17 $fl -I"$OUT/frozen" -o "$OUT/rand-$b" "$OUT/frozen/s1.c" "$HERE/wrap.c" "$HERE/rand_driver.c" -Wl,--wrap=s1_run
    python3 - "$OUT/witness.img" "$OUT/defined-$b.img" <<'PY'
import sys
out, keep = [], True
for line in open(sys.argv[1]):
    if line.startswith("P "): keep = line.split()[1] != "3"
    if keep: out.append(line)
open(sys.argv[2], "w").writelines(out)
PY
    S1_RES="$OUT/witness-$b.res" "$OUT/rand-$b" < "$OUT/defined-$b.img" > "$OUT/witness-$b.log" 2>&1
    echo "-- C build $b (images 1, 2, 4-7)"; python3 "$HERE/compare.py" "$OUT/witness-model.res" "$OUT/witness-$b.res"
done
python3 - "$OUT/witness.img" "$OUT/minc.img" <<'PY'
import sys
out, keep = [], False
for line in open(sys.argv[1]):
    if line.startswith("P "): keep = line.split()[1] == "3"
    if keep: out.append(line)
open(sys.argv[2], "w").writelines(out)
PY
echo "-- image 3 (ABS of the most negative value) under the sanitizer build:"
# wrap.c captures stderr during a run, so this image runs without it (nowrap.c)
cc -std=c17 -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all -I"$OUT/frozen" \
    -o "$OUT/nowrap-san" "$OUT/frozen/s1.c" "$HERE/nowrap.c" "$HERE/rand_driver.c"
"$OUT/nowrap-san" < "$OUT/minc.img" > "$OUT/minc-san.log" 2>&1 || echo "exit status $?"
grep -m1 -o "runtime error: .*" "$OUT/minc-san.log" || echo "(no sanitizer report)"
