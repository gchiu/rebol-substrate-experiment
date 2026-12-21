#!/bin/sh
# Run the GL-FV2 witness images (lean/S1/Witness2.lean, Witness3.lean) on the executable
# model and on the frozen C. EMPIRICAL: complements, does not replace, the proofs.
#   1. the model must give the theorems' results: status, exact step count, cells, output
#      (fault images: the exact fault step of FaultsExact.lean);
#   2. the halting images must agree exactly between the model and C (O0, O2, sanitizers);
#   3. the fault images are undefined behaviour in C: each runs alone on the sanitizer build
#      without wrap.c, and its first diagnosis must name the operation the theorem gives as
#      the cause (+ for ADD, - for SUB, * for MUL, negation for NEG).
# Usage: diff/witness_fv2.sh REPO OUT_DIR   (after lake build in lean/). Exit 1 on failure.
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
python3 "$HERE/witness_fv2.py" "$OUT/dump.txt" "$OUT/witness.img" "$OUT/witness.expect"
"$MODEL" 100000 < "$OUT/witness.img" > "$OUT/witness-model.res"
fail=0
echo "== 1. model against the theorems' results"
python3 "$HERE/regress_check.py" "$OUT/witness.expect" "$OUT/witness-model.res" || fail=1

select() {  # class out
    python3 - "$OUT/witness.img" "$OUT/witness.expect" "$1" "$2" <<'PY'
import sys
cls = {l.split()[0]: l.split()[2][6:] for l in open(sys.argv[2])}
out, keep = [], False
for line in open(sys.argv[1]):
    if line.startswith("P "): keep = cls[line.split()[1]] == sys.argv[3]
    if keep: out.append(line)
open(sys.argv[4], "w").writelines(out)
PY
}
select defined "$OUT/defined.img"; select ub "$OUT/ub.img"

echo "== 2. halting images: model against frozen C"
for b in O0 O2 san; do
    case $b in O0) fl=-O0;; O2) fl=-O2;; san) fl="-O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all";; esac
    cc -std=c17 $fl -I"$OUT/frozen" -o "$OUT/rand-$b" "$OUT/frozen/s1.c" "$HERE/wrap.c" "$HERE/rand_driver.c" -Wl,--wrap=s1_run
    S1_RES="$OUT/witness-$b.res" "$OUT/rand-$b" < "$OUT/defined.img" > "$OUT/witness-$b.log" 2>&1
    echo "-- C build $b"
    python3 "$HERE/compare.py" "$OUT/witness-model.res" "$OUT/witness-$b.res" | tee "$OUT/cmp-$b.txt"
    grep -q DISAGREE "$OUT/cmp-$b.txt" && fail=1
done

echo "== 3. fault images on the sanitizer build without wrap.c"
cc -std=c17 -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all -I"$OUT/frozen" \
    -o "$OUT/nowrap-san" "$OUT/frozen/s1.c" "$HERE/nowrap.c" "$HERE/rand_driver.c"
python3 - "$OUT/ub.img" "$OUT/witness.expect" "$OUT/nowrap-san" <<'PY' || fail=1
import sys, subprocess, re
exp = {l.split()[0]: l.split() for l in open(sys.argv[2])}
sym = {"ADD": "+", "SUB": "-", "MUL": "*"}
blocks, cur = [], []
for line in open(sys.argv[1]):
    cur.append(line)
    if line.strip() == "E": blocks.append("".join(cur)); cur = []
bad = 0
for b in blocks:
    pid = b.split()[1]
    e = dict(t.split("=", 1) for t in exp[pid][3:] if "=" in t)
    p = subprocess.run([sys.argv[3]], input=b, capture_output=True, text=True, timeout=60)
    m = re.search(r"runtime error: signed integer overflow: (-?\d+) ([-+*]) (-?\d+)", p.stderr)
    if e["cause"] == "NEG":
        m = re.search(r"runtime error: (negation) of (-?\d+)()", p.stderr)
        ok = m is not None
    else:
        ok = m is not None and m.group(2) == sym[e["cause"]]
    bad += not ok
    print(f"   image {pid} {e['name']}: theorem cause {e['cause']} at step {e['steps']}; C: "
          + (f"{m.group(1)} {m.group(2)} {m.group(3)}" if m else "no overflow report")
          + ("  ok" if ok else "  MISMATCH"))
sys.exit(1 if bad else 0)
PY
[ $fail -eq 0 ] && echo "WITNESSES: PASS" || echo "WITNESSES: FAIL"
exit $fail
