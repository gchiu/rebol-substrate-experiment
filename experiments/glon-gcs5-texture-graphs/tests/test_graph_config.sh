#!/bin/sh
# Negative texture-graph validation tests.
set -eu
BIN=./build/glon-gcs5
BASE=scene-texture-graph.gcs
TMP=${TMPDIR:-/tmp}/gcs5-graph-test-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

check_fail() {
    name=$1; file=$2
    if "$BIN" --material-test "$file" >/dev/null 2>&1; then
        echo "FAIL $name accepted"; exit 1
    fi
    echo "PASS $name rejected"
}

cp "$BASE" "$TMP/invalid-ref.gcs"
printf 'texture 3 size=256\nnode 0 op=transform input=99 sx=1 sy=1 output node=0\n' >> "$TMP/invalid-ref.gcs"
check_fail invalid-ref "$TMP/invalid-ref.gcs"

cp "$BASE" "$TMP/forward-ref.gcs"
printf 'texture 3 size=256\nnode 0 op=transform input=1 sx=1 sy=1\nnode 1 op=solid colour=1,2,3,255\noutput node=0\n' >> "$TMP/forward-ref.gcs"
check_fail forward-ref "$TMP/forward-ref.gcs"

cp "$BASE" "$TMP/duplicate-node.gcs"
printf 'node 0 op=solid colour=1,2,3,255\n' >> "$TMP/duplicate-node.gcs"
check_fail duplicate-node "$TMP/duplicate-node.gcs"

cp "$BASE" "$TMP/missing-input.gcs"
printf 'texture 3 size=256\nnode 0 op=transform sx=2 sy=1\noutput node=0\n' >> "$TMP/missing-input.gcs"
check_fail missing-input "$TMP/missing-input.gcs"

cp "$BASE" "$TMP/bad-param.gcs"
printf 'texture 3 size=256\nnode 0 op=noise seed=1 frequency=999\noutput node=0\n' >> "$TMP/bad-param.gcs"
check_fail bad-param "$TMP/bad-param.gcs"

cp "$BASE" "$TMP/unsupported-op.gcs"
printf 'texture 3 size=256\nnode 0 op=fractal\noutput node=0\n' >> "$TMP/unsupported-op.gcs"
check_fail unsupported-op "$TMP/unsupported-op.gcs"

cp "$BASE" "$TMP/duplicate-texture.gcs"
printf 'texture 0 size=256\n' >> "$TMP/duplicate-texture.gcs"
check_fail duplicate-texture "$TMP/duplicate-texture.gcs"

cp "$BASE" "$TMP/bad-size.gcs"
printf 'texture 3 size=1024\nnode 0 op=solid colour=1,2,3,255\noutput node=0\n' >> "$TMP/bad-size.gcs"
check_fail bad-size "$TMP/bad-size.gcs"

cp "$BASE" "$TMP/missing-texture.gcs"
printf 'material 7 type=graph texture=9 repeat=1\n' >> "$TMP/missing-texture.gcs"
check_fail missing-texture "$TMP/missing-texture.gcs"

cp "$BASE" "$TMP/malformed.gcs"
printf 'node nope\n' >> "$TMP/malformed.gcs"
check_fail malformed "$TMP/malformed.gcs"

echo "texture-graph validation: PASSED"
