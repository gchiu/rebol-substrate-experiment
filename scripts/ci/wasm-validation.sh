#!/usr/bin/env bash
# scripts/ci/wasm-validation.sh - GPK-1: build the WASM configurations from
# source and run the WASM acceptance tests in this tree.
#
#   bash scripts/ci/wasm-validation.sh OUT_DIR
#
# Needs emcc and node on PATH (EMSDK set: machine-integrity-wasm uses
# $EMSDK/upstream/emscripten/emcc).  Every .wasm is rebuilt with make -B from
# the tree's sources first, so a committed (possibly stale) module is never
# the one tested.  The rebuilt modules stay in this checkout and in OUT_DIR:
# nothing is committed, published or copied into docs/ (the Glon Book assets).
set -u
OUT=${1:?usage: wasm-validation.sh OUT_DIR}
mkdir -p "$OUT"
export INTEGRITY_NODE="${INTEGRITY_NODE:-$(command -v node)}"
export INTEGRITY_EMCC="${INTEGRITY_EMCC:-$(command -v emcc)}"
{
  echo "source $(git rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "emcc $(emcc --version | head -1)"
  echo "clang $(emcc -v 2>&1 | grep -m1 'clang version' | sed 's/.*clang version //')"
  echo "node $(node --version)"
} | tee "$OUT/toolchain.txt"
MODULES="web/demo.wasm standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm integrity/build/glon.wasm"
fail=0
echo "== rebuild every module from source (make -B)" | tee "$OUT/build.log"
for m in web/demo.js standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm integrity/build/glon.wasm; do
  if make -B --no-print-directory "$m" >> "$OUT/build.log" 2>&1; then echo "built $m" | tee -a "$OUT/build.log"
  else echo "BUILD FAIL $m" | tee -a "$OUT/build.log"; fail=1; fi
done
# glon-lib/ (the shipped core libraries) is read by the Kaka test
make --no-print-directory glon-lib >> "$OUT/build.log" 2>&1 || { echo "BUILD FAIL glon-lib" | tee -a "$OUT/build.log"; fail=1; }
TESTS="wasm-test wasm-standalone-test wasm-g1a-test wasm-traffic-test wasm-linda-test wasm-binding-test wasm-abi-test wasm-live-test wasm-primer-test wasm-kaka-test machine-integrity-wasm"
# machine-integrity-wasm's recipe runs ./integrity/parity.sh, which git stores
# without the executable bit (100644); the same recipe is run here through bash.
integrity() {
  make --no-print-directory integrity/build/glon.wasm glon &&
  bash ./integrity/parity.sh native &&
  bash ./integrity/parity.sh wasm integrity/build/glon.wasm "$INTEGRITY_NODE" &&
  echo "machine-integrity-wasm: PASS (native and WASM output as expected, identical)"
}
pass=0; n=0
: > "$OUT/results.txt"
for t in $TESTS; do
  n=$((n + 1))
  if [ "$t" = machine-integrity-wasm ]; then run() { integrity; }; else run() { make --no-print-directory "$t"; }; fi
  if run > "$OUT/$t.log" 2>&1; then r=PASS; pass=$((pass + 1)); else r=FAIL; fail=1; fi
  printf '%-24s %s  %s\n' "$t" "$r" "$(grep -E 'PASS|FAIL' "$OUT/$t.log" | tail -1 | cut -c1-110)" | tee -a "$OUT/results.txt"
done
echo "== modules (bytes sha256) rebuilt | committed in git" | tee "$OUT/sizes.txt"
for m in $MODULES; do
  b=$(stat -c %s "$m" 2>/dev/null || echo -); h=$(sha256sum "$m" 2>/dev/null | cut -c1-16)
  cb=$(git cat-file -s "HEAD:$m" 2>/dev/null || echo -)
  printf '%-28s %8s %s | committed %8s\n' "$m" "$b" "${h:--}" "$cb" | tee -a "$OUT/sizes.txt"
  [ -f "$m" ] && mkdir -p "$OUT/modules/$(dirname "$m")" && cp "$m" "$OUT/modules/$m"
done
echo "WASM_VALIDATION $([ $fail = 0 ] && echo PASS || echo FAIL) ($pass/$n tests)" | tee -a "$OUT/results.txt"
exit $fail
