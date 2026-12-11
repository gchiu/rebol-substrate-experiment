#!/bin/sh
# tests/config/net_test.sh -- GPK-2 HC2: the HTTPS client capability (`net`,
# glon_net.c over the system libcurl, modules/net.glon) on the Linux runner
# (make config-net-test).  Loopback test servers only (tests/net-hc2/
# server.py, a scratch CA from tests/net-hc2/make-certs.sh); no external host
# is contacted, apart from one DNS lookup of a name under .invalid.
#   1 existing builds are byte-identical to the base commit (-O2, no -g):
#     default, file+http, file+loop on general; the binary cost of net (text,
#     shared libraries, their installed size) from -O2 builds
#   2 CONFIG builds: Standard + net on general (direct/CONFIG parity, two
#     identical manifests, the budget check), net alone, file + http + net
#   3 TLS: a valid certificate works; wrong host, self-signed, expired and
#     untrusted issuer give tls-verify, a TLS 1.0/1.1-only server gives tls,
#     and none of those servers receives a request; the test CA is not trusted
#     without --net-ca-file
#   4 GET responses: status, body, header lookup in any case, 404 and 500 as
#     responses, all 256 byte values, request headers, refused headers
#   5 framing: Content-Length, chunked and close-delimited bodies are equal
#   6 limits: body cap at the boundary (Content-Length and chunked), the host
#     cap, a body too large for the loader heap, response header caps,
#     overall and connect deadlines (within 10% + 200 ms), redirect limit,
#     redirects 0, relative redirects, https -> http refused, credentials
#     dropped on a cross-origin redirect and kept on a same-origin one
#   7 grants and policy: no --allow-net (no request reaches the server),
#     --net-allow-host, plain http only to loopback, schemes, credentials in
#     URLs, DNS failure, connection refused, errors raised at once
#   8 no blocking: a 1.5 s file job finishes during a 2 s request
#   9 composition: GET JSON, json/decode, file/write, read back
#  10 http + net in one glon: a request before the listener starts works, a
#     request from a handler is refused (SIN! net unsupported)
#  11 memory use (max RSS) without a request and with 64 KiB / 128 KiB bodies
#  12 the default build is unchanged (profile and outputs)
# It builds glon about ten times: run it on the GPK-2 Linux runner.
# HC2_BASE names the commit before HC2 (default 3b1f29b9).  HC2_HTTP_BASE
# (default a1711506, WF-5 follow-up --http-static-public; 825576a4 WF-5 --http-static-cache; before it 0c5db27b, WF-2 follow-up; f722ff4b WF-2; before WF-2 0c7f0efe, before GL-RUNTIME-REQUEST-ISOLATION 73d43bae, before
# ACCT-R R3 df73bbf3, before R2 0035e86f) is the base for builds with the http feature: the GL-OPS-1
# change (concurrent transport workers, owner decision 2026-12-05) altered
# them on purpose.  Reviewed 2026-12-05 at -O2: only glon_http.c's functions,
# main (--http-threads) and the CivetWeb functions touched by -DREENTRANT_TIME
# and -DSTOP_FLAG_NEEDS_LOCK changed (.text +1,072 bytes, file size equal);
# the builds without http stayed byte-identical to 3b1f29b9.  Since ACCT-R R2
# (df73bbf3, --http-bridge, owner acceptance 2026-12-07) HC2_HTTP_BASE is
# df73bbf3: reviewed at -O2 against e4af963f, only glon_http.c's functions,
# its state and main (option parsing) changed (.text +3,296 bytes in each http
# build); no CivetWeb function changed and builds without http stayed
# byte-identical.  ACCT-R R3 (73d43bae, --http-root) likewise: glon_http.c
# and main only (.text +1,168..1,200 bytes), the rest byte-identical to
# ee066c53.  GL-RUNTIME-REQUEST-ISOLATION (0c7f0efe): only http_serve in
# glon_http.c changed (.text +240 bytes at -O2 in http,loop general); the
# builds without http are byte-identical.  GLON-WEB-FOUNDATION-01 WF-2
# (f722ff4b, owner approval 2026-12-11): only glon_http.c's functions, its
# state and main changed (.text +7,358 bytes at -O2 in MODULES=http server);
# no CivetWeb function changed.  WF-5 (825576a4): glon_http_run, main, the
# http state, and the CivetWeb functions that inline send_static_cache_header
# (the --http-static-cache hook) changed, .text +448 bytes at -O2 in
# MODULES=http server; builds without http byte-identical.  HC2_SKIP_BUILDS=1
# (development only) runs sections 3-9 and 11 against the glon already built
# (file + loop + net, with glon-lib/json.glon staged).
set -u
cd "$(dirname "$0")/../.."
ROOT=$(pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-net.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
OUT=${GPK2_NET_OUT:-}
[ -n "$OUT" ] && mkdir -p "$OUT"
note() { echo "  $1"; [ -n "$OUT" ] && echo "$1" >> "$OUT/measurements.txt"; return 0; }
BASE=${HC2_BASE:-3b1f29b9}
HTTP_BASE=${HC2_HTTP_BASE:-a1711506}
O2="-std=c17 -fwrapv -O2"

# ---- test servers ------------------------------------------------------------
CERTS=$tmp/certs STATE=$tmp/state
mkdir -p "$STATE"
sh tests/net-hc2/make-certs.sh "$CERTS" > "$tmp/certs.log" 2>&1 || { cat "$tmp/certs.log"; echo "GLON_CONFIG_NET FAIL (no certificates)"; exit 1; }
python3 -I -W ignore tests/net-hc2/server.py "$CERTS" "$STATE" > "$tmp/server.log" 2>&1 &
SERVER_PID=$!
trap 'touch "$STATE/stop"; kill $SERVER_PID 2>/dev/null' EXIT
i=0; while [ ! -f "$STATE/ports" ] && [ $i -lt 50 ]; do sleep 0.2; i=$((i + 1)); done
[ -f "$STATE/ports" ] || { cat "$tmp/server.log"; echo "GLON_CONFIG_NET FAIL (test servers did not start)"; exit 1; }
port() { sed -n "s/^$1=//p" "$STATE/ports"; }
G=https://localhost:$(port good)
G4=https://127.0.0.1:$(port good)
H=http://127.0.0.1:$(port http)
served() { grep -c "^$1 " "$STATE/requests.log" 2>/dev/null || true; }

NETF="--allow-net --net-ca-file $CERTS/ca.pem --net-report"
# case_ LABEL EXPECTED-LINE SOURCE [glon options...]: run report.glon and the
# source; pass when a line of stdout equals EXPECTED-LINE
case_() {
    lab=$1 exp=$2; printf '%s\n' "$3" > "$tmp/case.glon"; shift 3
    out=$(timeout 60 ./glon "$@" tests/net-hc2/report.glon "$tmp/case.glon" 2> "$tmp/case.err")
    if printf '%s\n' "$out" | grep -qxF "$exp"; then ok "$lab"
    else bad "$lab: expected '$exp', got '$(printf '%s' "$out" | tr '\n' '|')' $(grep -v 'libcurl\|: GET ' "$tmp/case.err" | tail -2 | tr '\n' ' ')"; fi
}
# the elapsed time --net-report gave for request 1 of the last case
elapsed() { sed -n 's/.*request 1: [a-z-]* after \([0-9]*\) ms.*/\1/p; s/.*request 1: ok [0-9]*, .*, \([0-9]*\) ms, .*/\1/p' "$tmp/case.err" | head -1; }
within() {  # within MEASURED SETTING: |m - s| <= s/10 + 200
    d=$(($1 - $2)); [ $d -lt 0 ] && d=$((-d)); [ $d -le $(($2 / 10 + 200)) ]
}

SKIP=${HC2_SKIP_BUILDS:-0}
echo "== 1 existing builds unchanged; the binary cost of net"
wt=$tmp/base
if [ "$SKIP" = 1 ]; then
    echo "  (skipped: HC2_SKIP_BUILDS=1)"
elif git worktree add --detach "$wt" "$BASE" > "$tmp/wt.log" 2>&1 &&
     git worktree add --detach "$wt-http" "$HTTP_BASE" >> "$tmp/wt.log" 2>&1; then
    for combo in ":constrained" "file,http:constrained" "file,loop:general"; do
        m=${combo%%:*} p=${combo#*:}
        case ",$m," in *,http,*) bw="$wt-http"; br=$HTTP_BASE ;; *) bw=$wt; br=$BASE ;; esac
        # CivetWeb's BUILD_DATE is the commit's UTC date (Makefile): the base
        # is built as it always is, the candidate with the base commit's own
        # date, so every byte is compared and only that stamp is normalised
        # (config-date-test checks the stamp itself)
        bd=$(TZ=UTC0 git log -1 --format=%cd --date=format-local:'%b %e %Y' "$br")
        (cd "$bw" && make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" > "$tmp/b.log" 2>&1) || bad "base build $combo"
        make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" CIVETWEB_BUILD_DATE="$bd" > "$tmp/c.log" 2>&1 || bad "build $combo: $(tail -3 "$tmp/c.log")"
        hb=$(sha256sum "$bw/glon" | cut -c1-16); hc=$(sha256sum glon | cut -c1-16)
        [ "$hb" = "$hc" ] && ok "MODULES='$m' MEM_PROFILE=$p: glon byte-identical to $br ($hc)" || bad "MODULES='$m' $p: $hb at $br, $hc now"
    done
    # glon is now file,loop on general at -O2: the base for the cost of net
    cp glon "$tmp/glon-nonet"
    make --no-print-directory glon MODULES=file,loop,net MEM_PROFILE=general CFLAGS="$O2" > "$tmp/c.log" 2>&1 || bad "build file,loop,net -O2: $(tail -3 "$tmp/c.log")"
    cp glon "$tmp/glon-net"
    tn=$(size -A "$tmp/glon-nonet" | awk '$1 == ".text" { print $2 }'); tw=$(size -A "$tmp/glon-net" | awk '$1 == ".text" { print $2 }')
    fn=$(stat -c %s "$tmp/glon-nonet"); fw=$(stat -c %s "$tmp/glon-net")
    note "MEASURE binary (-O2, general, file+loop -> file+loop+net): .text $tn -> $tw (+$((tw - tn)) bytes); file $fn -> $fw (+$((fw - fn)) bytes)"
    [ $((tw - tn)) -le 40960 ] && ok "net adds $((tw - tn)) bytes of text (target <= 40 KiB)" || bad "net adds $((tw - tn)) bytes of text"
    ldd "$tmp/glon-nonet" | awk '{ print $1 }' | sort > "$tmp/ldd-nonet"
    ldd "$tmp/glon-net" | awk '{ print $1 }' | sort > "$tmp/ldd-net"
    newlibs=$(comm -13 "$tmp/ldd-nonet" "$tmp/ldd-net" | tr '\n' ' ')
    sz=0; for l in $(ldd "$tmp/glon-net" | awk '$3 ~ /^\// { print $1 "=" $3 }'); do
        case " $newlibs " in *" ${l%%=*} "*) sz=$((sz + $(stat -L -c %s "${l#*=}"))) ;; esac
    done
    note "MEASURE shared libraries: $(wc -l < "$tmp/ldd-nonet") without net, $(wc -l < "$tmp/ldd-net") with net; new: $newlibs($((sz / 1024)) KiB of shared objects, already installed system libraries, not bundled)"
    note "MEASURE libcurl: $(pkg-config --modversion libcurl 2>/dev/null || echo '?') ($(dpkg-query -W -f '${Package} ${Version}' 'libcurl4*' 2>/dev/null | head -1))"
    ldd "$tmp/glon-net" | grep -q libcurl && ok "glon links the system's shared libcurl" || bad "no libcurl in ldd"
    git worktree remove --force "$wt" > /dev/null 2>&1
    git worktree remove --force "$wt-http" > /dev/null 2>&1
else
    bad "cannot check out $BASE / $HTTP_BASE: $(tail -2 "$tmp/wt.log")"
fi

echo "== 2 CONFIG builds, parity, manifests"
C=tests/config/net/net-file-general.config
if [ "$SKIP" != 1 ]; then
touch glon.c
make --no-print-directory glon MODULES=file,loop,net MEM_PROFILE=general > "$tmp/direct.log" 2>&1 || bad "direct build: $(tail -3 "$tmp/direct.log")"
hd=$(sha256sum glon | cut -c1-16)
touch glon.c
if make --no-print-directory CONFIG=$C config-check config-build > "$tmp/c1.log" 2>&1; then
    hc=$(sha256sum glon | cut -c1-16)
    [ "$hd" = "$hc" ] && ok "direct (MODULES=file,loop,net) and CONFIG builds give the same glon ($hc)" || bad "parity: direct $hd, CONFIG $hc"
    grep -q '^RESULT=ok' "$tmp/c1.log" && ok "config-check: $(grep '^BUDGET' "$tmp/c1.log" | tail -1)" || bad "config-check: $(grep -E '^(BUDGET|RESULT|ERROR)' "$tmp/c1.log" | tr '\n' ' ')"
    m=$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c1.log" | tail -1); cp "$m" "$tmp/m1.glon"
    [ -n "$OUT" ] && cp "$m" "$OUT/manifest-net-file-general.glon"
    grep -q 'dep: \["libcurl" "' "$tmp/m1.glon" && ok "the manifest records libcurl: $(grep 'dep: \["libcurl"' "$tmp/m1.glon" | sed 's/^ *//')" || bad "no libcurl in the manifest"
    touch glon.c
    make --no-print-directory CONFIG=$C config-build > "$tmp/c2.log" 2>&1 \
      && cmp -s "$tmp/m1.glon" "$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c2.log" | tail -1)" \
      && ok "a second CONFIG build gives an identical manifest" || bad "manifest not reproducible"
else
    bad "CONFIG build of $C: $(grep -E 'ERROR|error' "$tmp/c1.log" | head -3 | tr '\n' ' ')"
fi
fi

echo "== 3 TLS verification"
case_ "valid certificate (test CA via --net-ca-file): 200" "RESULT ok 200 12" "net/get \"$G/hello\" :t/ok :t/ko" $NETF
case_ "valid certificate by IP address (SAN IP:127.0.0.1): 200" "RESULT ok 200 12" "net/get \"$G4/hello\" :t/ok :t/ko" $NETF
for s in wrong self expired untrusted; do
    case_ "$s certificate: tls-verify" "RESULT fail tls-verify" \
        "net/get \"https://localhost:$(port $s)/hello\" :t/ok :t/ko" $NETF
    note "TLS $s: $(sed -n 's/.*request 1: tls-verify after [0-9]* ms: //p' "$tmp/case.err")"
done
if [ -n "$(port tls11)" ]; then
    case_ "TLS 1.0/1.1-only server: tls" "RESULT fail tls" "net/get \"https://localhost:$(port tls11)/hello\" :t/ok :t/ko" $NETF
    note "TLS tls11: $(sed -n 's/.*request 1: tls after [0-9]* ms: //p' "$tmp/case.err")"
else
    bad "the TLS 1.0/1.1-only test server could not start: $(cat "$tmp/server.log")"
fi
n=0; for s in wrong self expired untrusted tls11; do n=$((n + $(served $s))); done
[ $n = 0 ] && ok "no request reached a server that failed verification" || bad "$n request(s) reached failing servers"
case_ "without --net-ca-file the test CA is not trusted (system store): tls-verify" "RESULT fail tls-verify" "net/get \"$G/hello\" :t/ok :t/ko" --allow-net

echo "== 4 GET responses"
case_ "status 404 is a response" "RESULT ok 404 11" "net/get \"$G/status?code=404\" :t/ok :t/ko" $NETF
case_ "status 500 is a response" "RESULT ok 500 11" "net/get \"$G/status?code=500\" :t/ok :t/ko" $NETF
case_ "body, final URL, header lookup in any case, a missing header" "CHECK hello world|text/plain|text/plain|none|$G/hello" \
    "net/get \"$G/hello\" func [r] [ s/print s/+ s/+ s/+ s/+ s/+ s/+ s/+ s/+ s/+ \"CHECK \" s/slice net/body r 0 11 \"|\" net/header r \"content-type\" \"|\" net/header r \"CONTENT-Type\" \"|\" either = none net/header r \"x-none\" [ \"none\" ] [ \"found\" ] \"|\" net/url r ] :t/ko" $NETF
case_ "all 256 byte values arrive (512-byte body)" "BYTES 512 ok" \
    "net/get \"$G/bytes\" func [r] [ b: net/body r  good: 1  i: 0  loop/while [ < i 512 ] [ either = s/at b i - i * 256 / i 256 [ none ] [ good: 0 ] i: + i 1 ]  s/print s/+ s/+ \"BYTES \" s/from-int s/length b either good [ \" ok\" ] [ \" corrupt\" ] ] :t/ko" $NETF
case_ "request headers are sent (custom and Accept)" "ECHO 1 1" \
    "net/request reduce [ 'url \"$G/echo\" 'headers reduce [ \"X-Glon-Test\" \"hc2\" \"Accept\" \"application/json\" ] ] func [r] [ b: net/body r  s/print s/+ s/+ s/+ \"ECHO \" t/has b \"x-glon-test: hc2\" \" \" t/has b \"accept: application/json\" ] :t/ko" $NETF
case_ "a header value with CR LF: bad-spec" "RESULT fail bad-spec" \
    "net/request reduce [ 'url \"$G/echo\" 'headers reduce [ \"X-A\" mk-string [ 97 13 10 98 ] ] ] :t/ok :t/ko" $NETF
case_ "a header name with a space: bad-spec" "RESULT fail bad-spec" \
    "net/request reduce [ 'url \"$G/echo\" 'headers reduce [ \"X A\" \"b\" ] ] :t/ok :t/ko" $NETF
case_ "Content-Length set by the program: bad-spec (the host owns framing)" "RESULT fail bad-spec" \
    "net/request reduce [ 'url \"$G/echo\" 'headers reduce [ \"Content-Length\" \"5\" ] ] :t/ok :t/ko" $NETF
case_ "odd headers block: bad-spec" "RESULT fail bad-spec" \
    "net/request reduce [ 'url \"$G/echo\" 'headers reduce [ \"X-A\" ] ] :t/ok :t/ko" $NETF

echo "== 5 framing"
case_ "Content-Length and chunked HTTPS bodies are identical (1,000 bytes)" "FRAMES 1000 1" \
    "net/get \"$G/frame?mode=length\" func [a] [ net/get \"$G/frame?mode=chunked\" func [b] [ s/print s/+ s/+ \"FRAMES \" s/from-int s/length net/body a either str-eq net/body a net/body b [ \" 1\" ] [ \" 0\" ] ] :t/ko ] :t/ko" $NETF
case_ "HTTPS Content-Length 0: an empty 200" "RESULT ok 200 0" "net/get \"$G/frame?mode=length0\" :t/ok :t/ko" $NETF
case_ "HTTPS HTTP/1.0 with Content-Length: 200" "RESULT ok 200 1000" "net/get \"$G/frame?mode=http10-length\" :t/ok :t/ko" $NETF
# HC2: an HTTPS body delimited only by the connection closing is refused,
# because libcurl 8.x does not report a missing close_notify (truncation)
case_ "HTTPS close-delimited body, normal closure with close_notify: protocol" "RESULT fail protocol" "net/get \"$G/frame?mode=close\" :t/ok :t/ko" $NETF
grep -q "no Content-Length or chunked framing" "$tmp/case.err" && ok "the failure detail names the missing framing" || bad "close-delimited detail missing: $(head -c 300 "$tmp/case.err")"
case_ "HTTPS close-delimited body, abrupt TCP close without close_notify (truncation): protocol" "RESULT fail protocol" "net/get \"$G/frame?mode=close-abrupt\" :t/ok :t/ko" $NETF
case_ "HTTPS HTTP/1.0 close-delimited body: protocol" "RESULT fail protocol" "net/get \"$G/frame?mode=http10-close\" :t/ok :t/ko" $NETF
case_ "HTTPS Transfer-Encoding without chunked (close-delimited): protocol" "RESULT fail protocol" "net/get \"$G/frame?mode=te-gzip\" :t/ok :t/ko" $NETF
case_ "HTTPS 204 without length or chunking: a bodyless response" "RESULT ok 204 0" "net/get \"$G/bodyless?code=204\" :t/ok :t/ko" $NETF
case_ "HTTPS 304 without length or chunking: a bodyless response" "RESULT ok 304 0" "net/get \"$G/bodyless?code=304\" :t/ok :t/ko" $NETF
case_ "HTTPS close-delimited 302 as the final response (redirects 0): protocol" "RESULT fail protocol" "net/request reduce [ 'url \"$G/redirect-close\" 'redirects 0 ] :t/ok :t/ko" $NETF
case_ "HTTPS close-delimited 302 followed: the final response decides (200)" "RESULT ok 200 12" "net/get \"$G/redirect-close\" :t/ok :t/ko" $NETF
case_ "HTTPS redirect to a close-delimited final response: protocol" "RESULT fail protocol" "net/get \"$G/redir-to?url=%2Fframe%3Fmode%3Dclose\" :t/ok :t/ko" $NETF
case_ "plain http (loopback) close-delimited, normal closure: 1,000 bytes (unchanged)" "RESULT ok 200 1000" "net/get \"$H/frame?mode=close\" :t/ok :t/ko" $NETF
case_ "plain http (loopback) close-delimited, abrupt closure: 1,000 bytes (unchanged)" "RESULT ok 200 1000" "net/get \"$H/frame?mode=close-abrupt\" :t/ok :t/ko" $NETF
case_ "plain http (loopback) HTTP/1.0 close-delimited: 1,000 bytes (unchanged)" "RESULT ok 200 1000" "net/get \"$H/frame?mode=http10-close\" :t/ok :t/ko" $NETF

echo "== 6 limits"
case_ "max-body default 65,536: a 65,536-byte body arrives" "RESULT ok 200 65536" "net/get \"$G/big?n=65536\" :t/ok :t/ko" $NETF
case_ "65,537 bytes (Content-Length): too-large" "RESULT fail too-large" "net/get \"$G/big?n=65537\" :t/ok :t/ko" $NETF
case_ "65,537 bytes (chunked, refused while receiving): too-large" "RESULT fail too-large" "net/get \"$G/big-chunked?n=65537\" :t/ok :t/ko" $NETF
case_ "max-body 12 on a 12-byte body: 200" "RESULT ok 200 12" "net/request reduce [ 'url \"$G/hello\" 'max-body 12 ] :t/ok :t/ko" $NETF
case_ "max-body 11 on a 12-byte body: too-large" "RESULT fail too-large" "net/request reduce [ 'url \"$G/hello\" 'max-body 11 ] :t/ok :t/ko" $NETF
case_ "the host cap (131,072) arrives with max-body 131072" "RESULT ok 200 131072" "net/request reduce [ 'url \"$G/big?n=131072\" 'max-body 131072 ] :t/ok :t/ko" $NETF
case_ "max-body over the host cap: bad-spec" "RESULT fail bad-spec" "net/request reduce [ 'url \"$G/hello\" 'max-body 131073 ] :t/ok :t/ko" $NETF
case_ "a 300,000-byte body with --net-max-body 1048576: too-large (loader heap), no machine stop" "RESULT fail too-large" \
    "net/request reduce [ 'url \"$G/big?n=300000\" 'max-body 1048576 ] :t/ok :t/ko" $NETF --net-max-body 1048576
note "LIMIT loader: $(sed -n 's/.*too-large: //p' "$tmp/case.err" | head -1)"
case_ "70 response headers (cap 64): too-large" "RESULT fail too-large" "net/get \"$G/many-headers?n=70\" :t/ok :t/ko" $NETF
case_ "50 response headers: 200" "RESULT ok 200 3" "net/get \"$G/many-headers?n=50\" :t/ok :t/ko" $NETF
case_ "a 20,000-byte response header (cap 16 KiB): too-large" "RESULT fail too-large" "net/get \"$G/huge-header?n=20000\" :t/ok :t/ko" $NETF
case_ "overall deadline: timeout 1000 on a 3 s response" "RESULT fail timeout" "net/request reduce [ 'url \"$G4/slow?ms=3000\" 'timeout 1000 ] :t/ok :t/ko" $NETF
e=$(elapsed); within "${e:-0}" 1000 && ok "overall deadline fired at $e ms (1000 +- 300)" || bad "overall deadline at ${e:-?} ms"
note "DEADLINE overall 1000 ms: $e ms"
case_ "overall deadline on a slow body: timeout 1500, body after 4 s" "RESULT fail timeout" "net/request reduce [ 'url \"$G4/slow-body?ms=4000\" 'timeout 1500 ] :t/ok :t/ko" $NETF
e=$(elapsed); within "${e:-0}" 1500 && ok "slow-body deadline fired at $e ms (1500 +- 350)" || bad "slow-body deadline at ${e:-?} ms"
note "DEADLINE body 1500 ms: $e ms"
case_ "connect deadline: connect-timeout 1000 to a full backlog" "RESULT fail timeout" "net/request reduce [ 'url \"https://127.0.0.1:$(port blackhole)/\" 'connect-timeout 1000 ] :t/ok :t/ko" $NETF
e=$(elapsed); within "${e:-0}" 1000 && ok "connect deadline fired at $e ms (1000 +- 300)" || bad "connect deadline at ${e:-?} ms"
note "DEADLINE connect 1000 ms: $e ms"
case_ "the deadline spans redirects: 3 hops of 800 ms each, timeout 2000" "RESULT fail timeout" \
    "net/request reduce [ 'url \"$G4/slow-redirect?ms=800&n=3\" 'timeout 2000 ] :t/ok :t/ko" $NETF
e=$(elapsed); within "${e:-0}" 2000 && ok "the overall deadline fired across redirects at $e ms (2000 +- 400)" || bad "redirect deadline at ${e:-?} ms"
note "DEADLINE across 3 x 800 ms redirects, 2000 ms: $e ms"
case_ "3 hops of 300 ms within timeout 2000: 200" "RESULT ok 200 12" "net/request reduce [ 'url \"$G4/slow-redirect?ms=300&n=3\" 'timeout 2000 ] :t/ok :t/ko" $NETF
case_ "5 redirects (the default limit): 200" "RESULT ok 200 12" "net/get \"$G/redirect?n=5\" :t/ok :t/ko" $NETF
case_ "6 redirects: redirects" "RESULT fail redirects" "net/get \"$G/redirect?n=6\" :t/ok :t/ko" $NETF
case_ "redirects 0: the 302 is the response" "RESULT ok 302 0" "net/request reduce [ 'url \"$G/redirect?n=1\" 'redirects 0 ] :t/ok :t/ko" $NETF
case_ "redirects 11: bad-spec" "RESULT fail bad-spec" "net/request reduce [ 'url \"$G/redirect?n=1\" 'redirects 11 ] :t/ok :t/ko" $NETF
case_ "a relative Location: 200 at the final URL" "URL $G/hello" "net/get \"$G/relative\" func [r] [ s/print s/+ \"URL \" net/url r ] :t/ko" $NETF
case_ "https -> http redirect (to loopback): denied" "RESULT fail denied" "net/get \"$G/redir-to?url=$H/hello\" :t/ok :t/ko" $NETF
case_ "Authorization and Cookie kept on a same-origin redirect" "AUTH 1 1" \
    "net/request reduce [ 'url \"$G/redir-to?url=/echo\" 'headers reduce [ \"Authorization\" \"Bearer t0k\" \"Cookie\" \"c=1\" ] ] func [r] [ b: net/body r  s/print s/+ s/+ s/+ \"AUTH \" t/has b \"authorization: Bearer t0k\" \" \" t/has b \"cookie: c=1\" ] :t/ko" $NETF
case_ "Authorization and Cookie dropped on a cross-origin redirect (localhost -> 127.0.0.1); other headers kept" "AUTH 0 0 1" \
    "net/request reduce [ 'url \"$G/redir-to?url=$G4/echo\" 'headers reduce [ \"Authorization\" \"Bearer t0k\" \"Cookie\" \"c=1\" \"X-Keep\" \"k\" ] ] func [r] [ b: net/body r  s/print s/+ s/+ s/+ s/+ s/+ \"AUTH \" t/has b \"authorization:\" \" \" t/has b \"cookie:\" \" \" t/has b \"x-keep: k\" ] :t/ko" $NETF

echo "== 7 grants and policy"
: > "$STATE/requests.log"
case_ "no --allow-net: denied" "RESULT fail denied" "net/get \"$G/grant-probe\" :t/ok :t/ko" --net-ca-file "$CERTS/ca.pem"
[ "$(served good)" = 0 ] && ok "no request reached the server without --allow-net" || bad "a request reached the server without --allow-net"
case_ "--net-allow-host localhost: localhost allowed" "RESULT ok 200 12" "net/get \"$G/hello\" :t/ok :t/ko" $NETF --net-allow-host localhost
case_ "--net-allow-host localhost: 127.0.0.1 denied" "RESULT fail denied" "net/get \"$G4/hello\" :t/ok :t/ko" $NETF --net-allow-host localhost
case_ "--net-allow-host localhost: a redirect to 127.0.0.1 denied" "RESULT fail denied" "net/get \"$G/redir-to?url=$G4/hello\" :t/ok :t/ko" $NETF --net-allow-host localhost
case_ "plain http to loopback: allowed (tests)" "RESULT ok 200 12" "net/get \"$H/hello\" :t/ok :t/ko" $NETF
case_ "plain http to another host: denied (no lookup)" "RESULT fail denied" "net/get \"http://example.invalid/\" :t/ok :t/ko" $NETF
case_ "ftp scheme: bad-url" "RESULT fail bad-url" "net/get \"ftp://127.0.0.1/\" :t/ok :t/ko" $NETF
case_ "credentials in the URL: bad-url" "RESULT fail bad-url" "net/get \"https://u:p@localhost:$(port good)/hello\" :t/ok :t/ko" $NETF
case_ "a relative URL: bad-url" "RESULT fail bad-url" "net/get \"/hello\" :t/ok :t/ko" $NETF
case_ "a space in the URL: bad-url" "RESULT fail bad-url" "net/get \"https://localhost/a b\" :t/ok :t/ko" $NETF
case_ "DNS failure (.invalid): dns" "RESULT fail dns" "net/get \"https://hc2-no-such-host.invalid/\" :t/ok :t/ko" $NETF
case_ "connection refused: connect" "RESULT fail connect" "net/get \"https://127.0.0.1:1/\" :t/ok :t/ko" $NETF
case_ "an unknown spec key raises bad-spec at once" "RAISED net bad-spec" "t/try [ net/request reduce [ 'url \"$G/\" 'bogus 1 ] :t/ok :t/ko ]" $NETF
case_ "method POST raises unsupported at once (GET only in HC2)" "RAISED net unsupported" "t/try [ net/request reduce [ 'url \"$G/\" 'method \"POST\" ] :t/ok :t/ko ]" $NETF
case_ "a second request while one is queued raises busy" "RAISED net busy" "net/get \"$G/hello\" :t/ok :t/ko t/try [ net/get \"$G/hello\" :t/ok :t/ko ]" $NETF
case_ "a callback may issue the next request" "RESULT ok 404 11" "net/get \"$G/hello\" func [r] [ net/get \"$G/status?code=404\" :t/ok :t/ko ] :t/ko" $NETF
case_ "net/status of a non-response raises type" "RAISED type net-response" "t/try [ net/status [ 1 2 ] ]" $NETF

echo "== 8 no blocking: a file job completes while a request is in flight"
mkdir -p "$tmp/io"; printf 'file data\n' > "$tmp/io/data.txt"
FREAD='file/read "data.txt" func [d] [ s/print s/+ "FILE done " s/slice d 0 9 ] func [e] [ s/print "FILE failed" ]'
printf '%s\n' "$FREAD" > "$tmp/nb-file.glon"
printf '%s\n' "net/get \"$G4/slow?ms=2000\" func [r] [ s/print \"NET done\" ] :t/ko" "$FREAD" > "$tmp/nb.glon"
now_ms() { echo $(( $(date +%s%N) / 1000000 )); }
t0=$(now_ms)
fo=$(timeout 60 ./glon $NETF --io-root "$tmp/io" --allow-file-read --io-delay-ms 300 tests/net-hc2/report.glon "$tmp/nb-file.glon" 2> /dev/null)
tf=$(( $(now_ms) - t0 ))
t0=$(now_ms)
out=$(timeout 60 ./glon $NETF --io-root "$tmp/io" --allow-file-read --io-delay-ms 300 tests/net-hc2/report.glon "$tmp/nb.glon" 2> "$tmp/nb.err")
tb=$(( $(now_ms) - t0 ))
mx=$tf; [ $mx -lt 2000 ] && mx=2000
[ "$fo" = "FILE done file data" ] && [ "$(printf '%s' "$out" | tr '\n' '|')" = "FILE done file data|NET done" ] && [ $tb -le $((mx + 600)) ] && [ $tb -lt $((tf + 2000 - 400)) ] \
  && ok "a file read of $tf ms alone finished during a 2 s request: both done in $tb ms (serial: $((tf + 2000)) ms or more)" \
  || bad "no-blocking: file alone '$fo' $tf ms; together '$(printf '%s' "$out" | tr '\n' '|')' $tb ms $(tail -2 "$tmp/nb.err" | tr '\n' ' ')"
note "NOBLOCK file read alone $tf ms (--io-delay-ms 300), request 2000 ms, together $tb ms"

echo "== 9 composition: GET JSON -> json/decode -> file/write -> read back"
mkdir -p "$tmp/out"
printf '%s\n' "net/get \"$G/json\" func [r] [
    doc: json/decode net/body r
    file/write \"doc.json\" net/body r func [n] [
        file/read \"doc.json\" func [back] [
            s/print s/+ s/+ s/+ \"JSON \" json/object-get doc \"name\" \" \" either str-eq back net/body r [ \"same\" ] [ \"differs\" ]
        ] :t/ko
    ] :t/ko
] :t/ko" > "$tmp/comp.glon"
out=$(timeout 60 ./glon $NETF --io-root "$tmp/out" --allow-file-read --allow-file-write glon-lib/json.glon tests/net-hc2/report.glon "$tmp/comp.glon" 2> "$tmp/comp.err")
[ "$out" = "JSON glon same" ] && ok "GET /json, json/decode name=glon, written and read back identical" || bad "composition: '$out' $(tail -3 "$tmp/comp.err" | tr '\n' ' ')"

echo "== 11 memory (max RSS, this -O0 build)"
if [ -x /usr/bin/time ]; then
    printf 'none\n' > "$tmp/idle.glon"
    r0=$( { /usr/bin/time -f "RSS %M" ./glon $NETF tests/net-hc2/report.glon "$tmp/idle.glon" > /dev/null 2> "$tmp/t.err"; } ; sed -n 's/^RSS //p' "$tmp/t.err")
    printf '%s\n' "net/request reduce [ 'url \"$G/big?n=65536\" ] :t/ok :t/ko" > "$tmp/m1.glon"
    r1=$( { /usr/bin/time -f "RSS %M" ./glon $NETF tests/net-hc2/report.glon "$tmp/m1.glon" > /dev/null 2> "$tmp/t.err"; } ; sed -n 's/^RSS //p' "$tmp/t.err")
    printf '%s\n' "net/request reduce [ 'url \"$G/big?n=131072\" 'max-body 131072 ] :t/ok :t/ko" > "$tmp/m2.glon"
    r2=$( { /usr/bin/time -f "RSS %M" ./glon $NETF tests/net-hc2/report.glon "$tmp/m2.glon" > /dev/null 2> "$tmp/t.err"; } ; sed -n 's/^RSS //p' "$tmp/t.err")
    note "MEASURE max RSS (general, file+loop+net, -O0): no request $r0 KB, 64 KiB body $r1 KB, 128 KiB body $r2 KB"
    [ -n "$r1" ] && [ -n "$r2" ] && ok "max RSS: idle $r0 KB, 64 KiB $r1 KB, 128 KiB $r2 KB" || bad "RSS not measured"
else
    note "MEASURE max RSS: /usr/bin/time not available"
fi

[ "$SKIP" = 1 ] && { [ -n "$OUT" ] && cp "$tmp"/*.err "$OUT/" 2>/dev/null; echo "GLON_CONFIG_NET $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed; builds skipped)"; [ $fail = 0 ]; exit $?; }
echo "== 2b net alone (loop net) on general"
make --no-print-directory CONFIG=tests/config/net/net-general.config config-check config-build > "$tmp/n.log" 2>&1 \
  && grep -q '^RESULT=ok' "$tmp/n.log" && ok "net alone validates and builds: $(grep '^BUDGET' "$tmp/n.log" | tail -1)" || bad "net-general: $(grep -E 'ERROR|error' "$tmp/n.log" | head -3 | tr '\n' ' ')"
case_ "net alone: GET works" "RESULT ok 200 12" "net/get \"$G/hello\" :t/ok :t/ko" $NETF
case_ "net alone: denied without --allow-net" "RESULT fail denied" "net/get \"$G/hello\" :t/ok :t/ko"
nm glon 2>/dev/null | grep -q ' mg_start' && bad "net alone links CivetWeb" || ok "net alone does not link CivetWeb"

echo "== 10 http + net in one glon"
make --no-print-directory CONFIG=tests/config/net/net-http-general.config config-check config-build > "$tmp/h.log" 2>&1 \
  && grep -q '^RESULT=ok' "$tmp/h.log" && ok "file + http + loop + net validates and builds: $(grep '^BUDGET' "$tmp/h.log" | tail -1)" || bad "net-http-general: $(grep -E 'ERROR|error' "$tmp/h.log" | head -3 | tr '\n' ' ')"
HP=$((20000 + $$ % 20000))
printf '%s\n' "net/get \"$G/hello\" func [r] [ s/print \"BEFORE-LISTEN ok\" ] :t/ko
handler: func [request] [
    e: judge [ net/get \"$G/hello\" :t/ok :t/ko ]
    http/respond request 200 \"text/plain\" either sin? e [ s/+ \"refused \" t/name sin-id e ] [ \"not refused\" ]
    http/stop
]
http/listen $HP :handler" > "$tmp/srv.glon"
./glon $NETF --http-cert "$CERTS/good.pem" --host-bridge native tests/net-hc2/report.glon "$tmp/srv.glon" > "$tmp/srv.out" 2> "$tmp/srv.err" &
GP=$!
i=0; body=; while [ $i -lt 50 ] && [ -z "$body" ]; do sleep 0.2; body=$(curl -s --cacert "$CERTS/ca.pem" "https://localhost:$HP/" 2>/dev/null); i=$((i + 1)); done
wait $GP
grep -qx "BEFORE-LISTEN ok" "$tmp/srv.out" && ok "a request before http/listen completes before the listener starts" || bad "before-listen: $(cat "$tmp/srv.out" "$tmp/srv.err" | tail -3 | tr '\n' ' ')"
[ "$body" = "refused unsupported" ] && ok "net/get inside an http handler raises SIN! net unsupported; the server answers" || bad "handler: '$body' $(tail -3 "$tmp/srv.err" | tr '\n' ' ')"

echo "== 12 the default build"
make --no-print-directory glon > "$tmp/def.log" 2>&1 || bad "default build failed"
[ "$(make -s --no-print-directory glon-outputs)" = "glon glon-lib/binding.glon glon-lib/prelude.glon glon-lib/strings-ext.glon glon-lib/strings.glon" ] \
  && grep -q '^MEM_PROFILE ?= constrained$' Makefile && ok "make glon: profile constrained, outputs unchanged (no net)" || bad "default outputs or profile changed"
nm glon 2>/dev/null | grep -q curl_ && bad "the default glon links libcurl" || ok "the default glon does not link libcurl"

[ -n "$OUT" ] && cp "$tmp"/*.err "$OUT/" 2>/dev/null
echo "GLON_CONFIG_NET $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
