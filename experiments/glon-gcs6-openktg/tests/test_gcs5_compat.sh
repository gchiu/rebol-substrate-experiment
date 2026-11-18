#!/bin/sh
# Existing GCS-4/GCS-5 material identity and graph hashes must not regress.
set -eu
BIN=./build/glon-gcs6
OUT=$(mktemp)
trap 'rm -f "$OUT"' EXIT

"$BIN" --material-test scene-material-test.gcs > "$OUT"
grep -q 'hash=a3031153' "$OUT"
grep -q 'hash=d6cd7614' "$OUT"
grep -q 'hash=1ab09b52' "$OUT"
grep -q 'MATERIAL PASSED' "$OUT"
echo "PASS GCS-4 material hashes preserved"

"$BIN" --material-test scene-texture-graph.gcs > "$OUT"
grep -q 'hash=414a5e18' "$OUT"
grep -q 'hash=f1264c25' "$OUT"
grep -q 'hash=86d9fec5' "$OUT"
grep -q 'MATERIAL PASSED' "$OUT"
echo "PASS GCS-5 graph hashes preserved"
echo "GCS-4/GCS-5 compatibility: PASSED"
