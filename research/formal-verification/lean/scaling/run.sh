#!/bin/sh
# GL-FV2 Phase 3: check modules one at a time under the resource cap (wall CAP_S seconds,
# resident CAP_MB MB; a watchdog kills the lean process above it), writing .olean files so
# that later modules can import earlier ones.  Same cap as the Phase 1-2 comparison.
# Usage (from lean/, after `lake build S1`): scaling/run.sh FILE...
# Prints one line per file: file status wall_s peak_MB
CAP_S=${CAP_S:-600}; CAP_MB=${CAP_MB:-3500}
OUTD=.lake/p3
mkdir -p "$OUTD"
for f in "$@"; do
    mod=$(echo "$f" | sed 's/\.lean$//')
    mkdir -p "$OUTD/$(dirname "$mod")"
    out=$(mktemp); tm=$(mktemp)
    LEAN_PATH=.lake/build/lib/lean:$OUTD /usr/bin/time -f "%e %M" -o "$tm" \
        timeout "$CAP_S" lean -R . -o "$OUTD/$mod.olean" "$f" > "$out" 2>&1 &
    pid=$!; killed=""
    while kill -0 $pid 2>/dev/null; do
        lp=$(pgrep -f "^lean -R \. -o $OUTD/$mod.olean $f\$" | head -1)
        rss=$([ -n "$lp" ] && ps -o rss= -p "$lp" | awk '{print $1+0}')
        if [ "${rss:-0}" -gt $((CAP_MB * 1024)) ]; then kill "$lp"; killed="memcap"; fi
        sleep 1
    done
    wait $pid; rc=$?
    set -- $(grep -E "^[0-9.]+ [0-9]+$" "$tm" | tail -1) - 0
    status=ok
    [ $rc -ne 0 ] && status="fail(rc=$rc)"
    grep -q "maximum number of heartbeats" "$out" && status="heartbeat-cap"
    [ $rc -eq 124 ] && status="time-cap"
    [ -n "$killed" ] && status=$killed
    grep -q "error" "$out" && [ "$status" = ok ] && status="error"
    echo "$f $status ${1} $(( ${2} / 1024 ))"
    [ "$status" = ok ] || grep -m6 -A3 "error" "$out" | cut -c1-220
done
