#!/bin/sh
# Negative multi-room scene validation. Every malformed graph must fail safely.
set -eu
BIN=./build/glon-gcs3
BASE=scene-multiroom.gcs
TMP=${TMPDIR:-/tmp}/gcs3-config-test-$$
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

check_fail() {
    name=$1; file=$2
    if "$BIN" --multi-test "$file" >/dev/null 2>&1; then
        echo "FAIL $name accepted"; exit 1
    fi
    echo "PASS $name rejected"
}

cp "$BASE" "$TMP/duplicate-room.gcs"
printf 'room 1 x=0.0 z=15.0 width=10.0 depth=8.0 height=4.0\n' >> "$TMP/duplicate-room.gcs"
check_fail duplicate-room "$TMP/duplicate-room.gcs"

cp "$BASE" "$TMP/invalid-wall.gcs"
sed 's/wall=front/wall=side/' "$BASE" > "$TMP/invalid-wall.gcs"
check_fail invalid-wall "$TMP/invalid-wall.gcs"

cp "$BASE" "$TMP/impossible-connection.gcs"
sed 's/wall=front to=1 wall=back/wall=front to=1 wall=front/' "$BASE" > "$TMP/impossible-connection.gcs"
check_fail impossible-connection "$TMP/impossible-connection.gcs"

cp "$BASE" "$TMP/overlap.gcs"
sed 's/room 1 x=0.0 z=15.0/room 1 x=0.0 z=5.0/' "$BASE" > "$TMP/overlap.gcs"
check_fail overlap "$TMP/overlap.gcs"

cp "$BASE" "$TMP/duplicate-door.gcs"
printf 'connect room=0 wall=back to=1 wall=front door=0 width=2.0\n' >> "$TMP/duplicate-door.gcs"
check_fail duplicate-door "$TMP/duplicate-door.gcs"

cp "$BASE" "$TMP/out-of-bounds.gcs"
sed 's/x=-3.0 y=1.2 z=0.0/x=100.0 y=1.2 z=0.0/' "$BASE" > "$TMP/out-of-bounds.gcs"
check_fail out-of-bounds "$TMP/out-of-bounds.gcs"

grep -v '^connect ' "$BASE" > "$TMP/disconnected.gcs"
check_fail disconnected "$TMP/disconnected.gcs"

cp "$BASE" "$TMP/invalid-room.gcs"
sed 's/spawn room=0/spawn room=9/' "$BASE" > "$TMP/invalid-room.gcs"
check_fail invalid-room "$TMP/invalid-room.gcs"

cp "$BASE" "$TMP/malformed.gcs"
printf 'nonsense\n' >> "$TMP/malformed.gcs"
check_fail malformed "$TMP/malformed.gcs"

echo "multi-room validation: PASSED"
