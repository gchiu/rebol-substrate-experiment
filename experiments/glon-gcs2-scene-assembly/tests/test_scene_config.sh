#!/bin/sh
# Negative scene-description validation tests. Expect every malformed file to fail.
set -eu
BIN=./build/glon-gcs2
BASE=scene-third.gcs
TMP=${TMPDIR:-/tmp}/gcs2-config-test-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

check_fail() {
    name=$1; file=$2
    if "$BIN" --scene-test "$file" >/dev/null 2>&1; then
        echo "FAIL $name accepted"
        exit 1
    fi
    echo "PASS $name rejected"
}

cp "$BASE" "$TMP/duplicate.gcs"
printf 'component door 0 host=door.0 init=0\n' >> "$TMP/duplicate.gcs"
check_fail duplicate "$TMP/duplicate.gcs"

cp "$BASE" "$TMP/invalid-link.gcs"
printf 'link switch 2 light 0\n' >> "$TMP/invalid-link.gcs"
check_fail invalid-link "$TMP/invalid-link.gcs"

cp "$BASE" "$TMP/out-of-range.gcs"
sed 's/place door 0 x=0.0/place door 0 x=100.0/' "$BASE" > "$TMP/out-of-range.gcs"
check_fail out-of-range "$TMP/out-of-range.gcs"

cp "$BASE" "$TMP/unsupported.gcs"
printf 'primitive crate\n' >> "$TMP/unsupported.gcs"
check_fail unsupported "$TMP/unsupported.gcs"

cp "$BASE" "$TMP/malformed.gcs"
printf 'nonsense\n' >> "$TMP/malformed.gcs"
check_fail malformed "$TMP/malformed.gcs"

echo "scene-config validation: PASSED"
