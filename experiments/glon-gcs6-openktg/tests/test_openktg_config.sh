#!/bin/sh
# GCS-6 OpenKTG adapter validation and backend boundary tests.
set -eu
BIN=./build/glon-gcs6
BASE=scene-openktg-test.gcs
TMP=${TMPDIR:-/tmp}/gcs6-openktg-test-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

"$BIN" --oktg-test "$BASE" > "$TMP/valid"
grep -q 'openktg' "$TMP/valid"
grep -q 'PASSED' "$TMP/valid"
grep -q 'repeated=identical' "$TMP/valid"
grep -q 'graph=probe-normal' "$TMP/valid"
grep -q 'hits=1' "$TMP/valid"
echo "PASS openktg valid/repeated generation"

cp "$BASE" "$TMP/backend-alias.gcs"
sed 's/type=openktg/backend=openktg/' "$TMP/backend-alias.gcs" > "$TMP/x" && mv "$TMP/x" "$TMP/backend-alias.gcs"
"$BIN" --oktg-test "$TMP/backend-alias.gcs" > "$TMP/alias"
grep -q 'PASSED' "$TMP/alias"
echo "PASS backend=openktg alias"

"$BIN" --oktg-pixel-test > "$TMP/pixels"
grep -q 'value=0,0,0,255' "$TMP/pixels"
grep -q 'value=128,128,128,255' "$TMP/pixels"
grep -q 'value=255,255,255,255' "$TMP/pixels"
grep -q 'PASSED' "$TMP/pixels"
echo "PASS pixel conversion min/mid/max"

check_bad() {
    name=$1; file=$2
    if "$BIN" --oktg-test "$file" >/dev/null 2>&1; then
        echo "FAIL $name accepted"; exit 1
    fi
    echo "PASS $name rejected"
}

cp "$BASE" "$TMP/bad-backend.gcs"
sed 's/type=openktg/type=plasma/' "$TMP/bad-backend.gcs" > "$TMP/x" && mv "$TMP/x" "$TMP/bad-backend.gcs"
check_bad bad-backend "$TMP/bad-backend.gcs"

cp "$BASE" "$TMP/unsupported.gcs"
sed 's/op=noise/op=plasma/' "$TMP/unsupported.gcs" > "$TMP/x" && mv "$TMP/x" "$TMP/unsupported.gcs"
check_bad unsupported-op "$TMP/unsupported.gcs"

cp "$BASE" "$TMP/bad-param.gcs"
sed 's/freq_x=4/freq_x=9/' "$TMP/bad-param.gcs" > "$TMP/x" && mv "$TMP/x" "$TMP/bad-param.gcs"
check_bad bad-param "$TMP/bad-param.gcs"

cp "$BASE" "$TMP/duplicate.gcs"
printf 'openktg probe size=256\n' >> "$TMP/duplicate.gcs"
check_bad duplicate-name "$TMP/duplicate.gcs"

cp "$BASE" "$TMP/invalid-ref.gcs"
printf 'oktg_node 1 op=transform input=5 sx=1 sy=1 rotation=0 tx=0 ty=0\noktg_output node=1\n' >> "$TMP/invalid-ref.gcs"
check_bad invalid-ref "$TMP/invalid-ref.gcs"

cp "$BASE" "$TMP/cycle.gcs"
sed 's/input=0/input=2/' "$TMP/cycle.gcs" > "$TMP/x" && mv "$TMP/x" "$TMP/cycle.gcs"
check_bad forward-ref "$TMP/cycle.gcs"

# 16 live sources -> 17 images > 8 MiB budget.
cp "$BASE" "$TMP/budget.gcs"
sed '/^openktg probe size=256/,$d' "$BASE" > "$TMP/budget.gcs"
printf 'openktg budget size=256\n' >> "$TMP/budget.gcs"
i=0; while [ $i -lt 16 ]; do printf 'oktg_node %d op=flat colour=%d,40,50,255\n' "$i" "$((i*10))" >> "$TMP/budget.gcs"; i=$((i+1)); done
i=16; while [ $i -lt 32 ]; do k=$((i-16)); a=$(((k%8)*2)); b=$((a+1)); printf 'oktg_node %d op=blend a=%d b=%d mode=screen amount=0.5\n' "$i" "$a" "$b" >> "$TMP/budget.gcs"; i=$((i+1)); done
printf 'oktg_output node=31\nmaterial 0 type=openktg graph=budget repeat=2\n' >> "$TMP/budget.gcs"
printf 'surface wall material=0\nsurface floor material=0\nsurface ceiling material=0\nsurface door material=0\nsurface bed material=0\nsurface panel material=0\n' >> "$TMP/budget.gcs"
check_bad budget-exhaustion "$TMP/budget.gcs"

# A failed preparation must not prevent a following valid preparation.
"$BIN" --oktg-test "$BASE" > "$TMP/after-failure"
grep -q 'PASSED' "$TMP/after-failure"
echo "PASS failed-generation cleanup / repeated preparation"
echo "openktg validation: PASSED"
