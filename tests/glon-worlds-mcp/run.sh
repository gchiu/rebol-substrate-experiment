#!/bin/sh
# Build Glon with the connector's profile and run both tests side by side.
# official_client.py needs the Python package "mcp"; without it, it is skipped.
set -eu
cd "$(dirname "$0")/../.."
WORLDS_PROFILE=server-https-mcp ./scripts/worlds-build.sh
out=$(mktemp -d)
python3 tests/glon-worlds-mcp/acceptance.py >"$out/acceptance" 2>&1 & first=$!
second=
if python3 -c 'import mcp' 2>/dev/null; then
    python3 tests/glon-worlds-mcp/official_client.py >"$out/official" 2>&1 & second=$!
else
    echo "SKIPPED: official_client.py (the Python package mcp is not installed)"
fi
code=0
wait "$first" || code=1
[ -z "$second" ] || wait "$second" || code=1
cat "$out"/*
rm -r "$out"
exit $code
