#!/bin/sh
# GL-FV2-R permanent regression test: the curated corpus of regress_corpus.py on
# the executable model and on the frozen C. EMPIRICAL; proves nothing.
#   1. the model's results must match the expectations (badOpcode state, rendering, ...);
#   2. "defined" images: model and C (O0, O2, sanitizers) must agree exactly;
#   3. "divergent" images (badHost): C's behaviour is shown, not compared;
#   4. "ub" images: run one at a time on the sanitizer build without wrap.c; the
#      first diagnosis is shown (unsequenced UB is not detectable by UBSan).
# Usage: diff/regress.sh REPO OUT_DIR   (after lake build in lean/). Exit 1 on failure.
set -eu
REPO=$1; OUT=$2
HERE=$(cd "$(dirname "$0")" && pwd)
MODEL="$HERE/../lean/.lake/build/bin/s1model"
[ -x "$MODEL" ] || { echo "build the model runner first: (cd lean && lake build)"; exit 2; }
mkdir -p "$OUT/frozen"
TAG=$(git -C "$REPO" rev-parse 's1-frozen-v1^{commit}')
[ "$TAG" = f90496c26dc45c7a387d8fc8639cd2781507d3d2 ] || { echo "s1-frozen-v1 is $TAG"; exit 2; }
for f in s1.c s1.h; do git -C "$REPO" show "s1-frozen-v1:$f" > "$OUT/frozen/$f"; done
python3 "$HERE/regress_corpus.py" "$OUT/regress.img" "$OUT/regress.expect"
"$MODEL" 100000 < "$OUT/regress.img" > "$OUT/regress-model.res"
fail=0
echo "== 1. model against the expectations"
python3 "$HERE/regress_check.py" "$OUT/regress.expect" "$OUT/regress-model.res" || fail=1

select() {  # class out
    python3 - "$OUT/regress.img" "$OUT/regress.expect" "$1" "$2" <<'PY'
import sys
cls = {l.split()[0]: l.split()[2][6:] for l in open(sys.argv[2])}
out, keep = [], False
for line in open(sys.argv[1]):
    if line.startswith("P "): keep = cls[line.split()[1]] == sys.argv[3]
    if keep: out.append(line)
open(sys.argv[4], "w").writelines(out)
PY
}
select defined "$OUT/defined.img"; select divergent "$OUT/divergent.img"; select ub "$OUT/ub.img"

echo "== 2. defined images: model against frozen C"
for b in O0 O2 san; do
    case $b in O0) fl=-O0;; O2) fl=-O2;; san) fl="-O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all";; esac
    cc -std=c17 $fl -I"$OUT/frozen" -o "$OUT/rand-$b" "$OUT/frozen/s1.c" "$HERE/wrap.c" "$HERE/rand_driver.c" -Wl,--wrap=s1_run
    S1_RES="$OUT/defined-$b.res" "$OUT/rand-$b" < "$OUT/defined.img" > "$OUT/defined-$b.log" 2>&1
    echo "-- C build $b"
    python3 "$HERE/compare.py" "$OUT/regress-model.res" "$OUT/defined-$b.res" | tee "$OUT/cmp-$b.txt"
    grep -q DISAGREE "$OUT/cmp-$b.txt" && fail=1
done

echo "== 3. divergent images (badHost): what C does (model: fault:badhost, not compared)"
S1_RES="$OUT/divergent-O0.res" "$OUT/rand-O0" < "$OUT/divergent.img" > /dev/null 2>&1
python3 - "$OUT/divergent-O0.res" <<'PY'
import sys
pid = None
for line in open(sys.argv[1]):
    if line.startswith("R "): pid = line.split()[1]; st = line.split()[2]
    if line.startswith("X "): print(f"   image {pid}: C status {st}, stderr {bytes.fromhex(line[2:].strip()).decode()!r}")
PY

echo "== 4. UB images on the sanitizer build without wrap.c (model status in brackets)"
cc -std=c17 -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all -I"$OUT/frozen" \
    -o "$OUT/nowrap-san" "$OUT/frozen/s1.c" "$HERE/nowrap.c" "$HERE/rand_driver.c"
python3 - "$OUT/ub.img" "$OUT/regress.expect" "$OUT/nowrap-san" "$OUT" <<'PY'
import sys, subprocess, re
exp = {l.split()[0]: l.split()[1] for l in open(sys.argv[2])}
blocks, cur = [], []
for line in open(sys.argv[1]):
    cur.append(line)
    if line.strip() == "E": blocks.append("".join(cur)); cur = []
for b in blocks:
    pid = b.split()[1]
    p = subprocess.run([sys.argv[3]], input=b, capture_output=True, text=True, timeout=60)
    m = re.search(r"runtime error: [^\n]*|ERROR: AddressSanitizer: [\w-]+", p.stderr)
    print(f"   image {pid} [{exp[pid]}]: exit {p.returncode}; "
          + (m.group(0)[:110] if m else "no sanitizer report (stderr: %r)" % p.stderr[:60]))
PY
[ $fail -eq 0 ] && echo "REGRESSION: PASS" || echo "REGRESSION: FAIL"
exit $fail
