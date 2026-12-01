#!/bin/sh
# distributions/worlds/verify-base.sh -- check a development-base glon:
# it starts, loads task.glon and loop.glon, iterates at constant
# return-stack depth, interleaves yielding tasks and survives forced
# collections (including after deeper yields: GC-STALE-TREC).
#
#   sh distributions/worlds/verify-base.sh [GLON]      (default ./glon)
#
# Takes about 1.5 minutes (three million-step loops, 100,000 task steps).
set -u
GLON=${1:-./glon}
dir=$(dirname "$0")
grep -q '^modules=.*task' .glon-config && grep -q '^modules=.*loop' .glon-config && \
    grep -q 'profile=server-https' .glon-config || {
    echo "verify-base: FAIL: .glon-config is not a server-https build with task and loop:"; cat .glon-config; exit 1; }
out=$("$GLON" "$dir/verify-base.glon" 2>&1); rc=$?
want=$(cat "$dir/verify-base.expected")
if [ $rc -eq 0 ] && [ "$out" = "$want" ]; then
    echo "verify-base: PASS ($(sed -n 's/ cc=.*//p' .glon-config))"
    exit 0
fi
echo "verify-base: FAIL (exit $rc)"
echo "--- got";  echo "$out"
echo "--- want"; echo "$want"
exit 1
