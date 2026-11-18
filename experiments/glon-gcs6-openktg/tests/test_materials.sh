#!/bin/sh
# Deterministic material generation, cache, parsing and validation tests.
set -eu
BIN=./build/glon-gcs6
OUT=$(mktemp)
TMP=${TMPDIR:-/tmp}/gcs6-material-test-$$
mkdir -p "$TMP"
trap 'rm -f "$OUT"; rm -rf "$TMP"' EXIT

"$BIN" --material-test scene-material-test.gcs > "$OUT"
grep -q 'MATERIAL scene-material-test.gcs materials=4 cache=3 hits=1 misses=3' "$OUT"
grep -q 'repeated_hash=identical' "$OUT"
grep -q 'MATERIAL PASSED' "$OUT"
H0=$(grep 'MATERIAL id=0 ' "$OUT" | sed 's/.*hash=//;s/ .*//')
H1=$(grep 'MATERIAL id=1 ' "$OUT" | sed 's/.*hash=//;s/ .*//')
[ -n "$H0" ] && [ -n "$H1" ]
[ "$H0" != "$H1" ]
echo "PASS deterministic pixel hashes and cache hit"
echo "PASS different material parameters change output"

"$BIN" --material-test scene-material-test-variant.gcs > "$OUT.variant"
V0=$(grep 'MATERIAL id=0 ' "$OUT.variant" | sed 's/.*hash=//;s/ .*//')
[ "$V0" != "$H0" ]
echo "PASS different recipe/seed changes output"

check_bad() {
    name=$1; file=$2
    if "$BIN" --material-test "$file" >/dev/null 2>&1; then
        echo "FAIL $name accepted"; exit 1
    fi
    echo "PASS $name rejected"
}
cp scene-material-test.gcs "$TMP/duplicate.gcs"
printf 'material 0 type=brushed-metal seed=1 base=1,2,3\n' >> "$TMP/duplicate.gcs"
check_bad duplicate "$TMP/duplicate.gcs"
cp scene-material-test.gcs "$TMP/invalid-ref.gcs"
printf 'surface wall material=7\n' >> "$TMP/invalid-ref.gcs"
check_bad invalid-ref "$TMP/invalid-ref.gcs"
cp scene-material-test.gcs "$TMP/out-of-range.gcs"
sed 's/strength=0.2/strength=9.0/' "$TMP/out-of-range.gcs" > "$TMP/out-of-range.tmp"
mv "$TMP/out-of-range.tmp" "$TMP/out-of-range.gcs"
check_bad out-of-range "$TMP/out-of-range.gcs"
cp scene-material-test.gcs "$TMP/unsupported.gcs"
sed 's/type=brushed-metal/type=plasma/' "$TMP/unsupported.gcs" > "$TMP/unsupported.tmp"
mv "$TMP/unsupported.tmp" "$TMP/unsupported.gcs"
check_bad unsupported "$TMP/unsupported.gcs"
cp scene-material-test.gcs "$TMP/malformed.gcs"
printf 'material nope\n' >> "$TMP/malformed.gcs"
check_bad malformed "$TMP/malformed.gcs"
echo "material validation: PASSED"
rm -f "$OUT.variant"
