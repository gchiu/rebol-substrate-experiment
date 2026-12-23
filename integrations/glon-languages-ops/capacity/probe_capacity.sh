#!/usr/bin/env bash
# GL-LANG-OPS-JAN27 measure the classroom app's remaining load-time capacity.
#
#   probe_capacity.sh APP.glon RUNTIME_DIR WORKDIR PORT
#
# Starts the production runtime (glon-o2, web.glon) on copies of APP with
# padding inserted in the outer block just before the final app/start call, on a loopback port with
# a throwaway io-root, and finds the largest padding that still loads:
#   A  top-level  "zzN: func [] [ none ]"          (4 outer-block values, 1 site, 1 global)
#   B  nested     "do [ zzN: func [] [ none ] ]"   (inside one extra do-block: 1 site, 1 global)
#   C  top-level  "zzN: 0"                         (2 outer-block values, 0 sites, 1 global)
#   D  nested     "do [ zzN: 0 ]"                  (globals only)
# Reports the runtime's error text at the first failing size. Never touches
# the live service. Read-only towards the runtime and app files.
set -euo pipefail
APP=$1 RT=$2 W=$3 PORT=$4
mkdir -p "$W"
LAST=$(grep -n -E '^app/start$' "$APP" | tail -1 | cut -d: -f1 || true)
[ -n "$LAST" ] || { echo "no top-level app/start line"; exit 1; }
CERT=/home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem

variant() {   # variant KIND N -> path
  local kind=$1 n=$2 f="$W/app-$1-$2.glon" i pad=""
  case $kind in
    A) for i in $(seq 1 "$n"); do pad+="zzpad$i: func [] [ none ]"$'\n'; done ;;
    C) for i in $(seq 1 "$n"); do pad+="zzpad$i: 0"$'\n'; done ;;
    B) pad="do ["$'\n'; for i in $(seq 1 "$n"); do pad+="    zzpad$i: func [] [ none ]"$'\n'; done; pad+="]"$'\n' ;;
    D) pad="do ["$'\n'; for i in $(seq 1 "$n"); do pad+="    zzpad$i: 0"$'\n'; done; pad+="]"$'\n' ;;
  esac
  { head -n $((LAST - 1)) "$APP"; [ "$n" -gt 0 ] && printf '%s' "$pad"; tail -n +"$LAST" "$APP"; } | sed "s/http\/listen 9455 /http\/listen $PORT /" > "$f"
  echo "$f"
}
loads() {     # loads FILE -> 0 if the app reaches "listening"
  local f=$1 io; io=$(mktemp -d "$W/io.XXXX")
  timeout 15 "$RT/glon-o2" --http-bridge --host-bridge native --http-cert "$CERT" --http-bind 127.0.0.1 \
     --http-max-body 12288 --http-root "$W" --io-root "$io" --allow-file-read --allow-file-write \
     "$RT/web.glon" "$f" > "$f.out" 2>&1 &
  local pid=$! ok=1 i
  for i in $(seq 1 60); do
    if grep -q "listening on" "$f.out"; then ok=0; break; fi
    kill -0 $pid 2>/dev/null || break
    sleep 0.25
  done
  kill $pid 2>/dev/null || true; wait $pid 2>/dev/null || true
  return $ok
}
search() {    # largest N in [0, HI] that loads, by bisection; prints N and the failure text
  local kind=$1 hi=$2 lo=0 mid f
  f=$(variant "$kind" 0); loads "$f" || { echo "$kind: the unpadded app does not load: $(tail -2 "$f.out" | tr '\n' ' ')"; return; }
  f=$(variant "$kind" "$hi")
  if loads "$f"; then echo "$kind: loads with $hi (search limit)"; return; fi
  while [ $((hi - lo)) -gt 1 ]; do
    mid=$(( (lo + hi) / 2 )); f=$(variant "$kind" $mid)
    if loads "$f"; then lo=$mid; else hi=$mid; fi
  done
  f=$(variant "$kind" $hi); loads "$f" || true
  echo "$kind: max $lo; at $hi: $(grep -v -E '^\s*$' "$f.out" | tail -2 | tr '\n' ' ' | cut -c1-200)"
}
echo "app $(sha256sum "$APP" | cut -c1-16) runtime $(sha256sum "$RT/glon-o2" | cut -c1-16)"
search A 64
search B 256
search C 64
search D 512
