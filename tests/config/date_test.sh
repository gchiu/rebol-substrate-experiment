#!/bin/sh
# tests/config/date_test.sh -- GPK-2: no uncontrolled __DATE__/__TIME__ in glon.
# It needs no second calendar day.  A compiler wrapper (date-cc.sh) forces
# __DATE__, __TIME__ and __TIMESTAMP__ to far-apart values in every compile.
# For an http glon built directly (constrained {file,http}) and through
# CONFIG (worlds-base: server-https {file,http,task,loop}, -O2):
#   - the normal build carries the pinned CivetWeb BUILD_DATE (the source
#     commit's UTC date), and keeps the same bytes when every compile is
#     told it is 2000-01-01 or 2099-12-31: nothing follows the clock;
#   - the build before the pin (BUILD_DATE dropped), compiled on the
#     commit's UTC date, has the same bytes as the pinned build: the pin
#     changes nothing else.
# Control: without the pin, the two forced dates give different bytes, so
# the check can see a __DATE__ contribution.  The default build (no http)
# must be date-independent too.  It rebuilds glon and civetweb.o many
# times: run it on the GPK-2 Linux runner (make config-date-test).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-date.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
W="sh tests/config/date-cc.sh"
BD=$(TZ=UTC0 git log -1 --format=%cd --date=format-local:'%b %e %Y')
BDU=$(printf '%s' "$BD" | tr ' ' _)
echo "pinned BUILD_DATE '$BD': commit $(git rev-parse --short=12 HEAD) at $(TZ=UTC0 git log -1 --format=%cd --date=format-local:'%Y-%m-%dT%H:%M:%SZ')"
D1="GPK2_FAKE_DATE=Jan__1_2000 GPK2_FAKE_TIME=00:00:01"
D2="GPK2_FAKE_DATE=Dec_31_2099 GPK2_FAKE_TIME=23:59:59"
n=0
# hb "ENV..." MAKEARGS...: relink glon (CC changes rebuild civetweb.o through
# its stamp) and print the sha256 (first 16) of ./glon
hb() {
    n=$((n + 1)); e=$1; shift
    touch glon.c
    if env $e make --no-print-directory glon "$@" > "$tmp/$n.log" 2>&1; then
        cp glon "$tmp/glon-$n"; sha256sum glon | cut -c1-16
    else echo "failed-$n"; echo "  (build $n failed, $tmp/$n.log:)" >&2; tail -5 "$tmp/$n.log" >&2; fi
}

check() {  # check LABEL MAKEARGS...
    lab=$1; shift
    echo "== $lab"
    a=$(hb "" "$@"); ai=$n
    if grep -a -q -F "$BD" "$tmp/glon-$ai" 2>/dev/null; then ok "$lab: glon $a carries BUILD_DATE '$BD'"
    else bad "$lab: glon $a does not carry '$BD'"; fi
    b=$(hb "$D1" CC="$W" "$@"); c=$(hb "$D2" CC="$W" "$@")
    [ "$a" = "$b" ] && [ "$a" = "$c" ] && ok "$lab: same bytes built 'on' 2000-01-01 and 2099-12-31 ($a)" \
        || bad "$lab: bytes follow the build date: normal $a, 2000 $b, 2099 $c"
    o=$(hb "GPK2_DROP_BUILD_DATE=1 GPK2_FAKE_DATE=$BDU" CC="$W" "$@")
    [ "$a" = "$o" ] && ok "$lab: the build before the pin, on the commit's UTC date, is identical ($o): only the stamp changed" \
        || bad "$lab: unpinned build on '$BD' gives $o, pinned $a"
}

check "direct: make glon MODULES=file,http MEM_PROFILE=constrained" MODULES=file,http MEM_PROFILE=constrained
check "CONFIG: make CONFIG=config/samples/worlds-base.config glon" CONFIG=config/samples/worlds-base.config

echo "== control: without the pin the date shows"
e=$(hb "GPK2_DROP_BUILD_DATE=1 $D1" CC="$W" MODULES=file,http MEM_PROFILE=constrained)
f=$(hb "GPK2_DROP_BUILD_DATE=1 $D2" CC="$W" MODULES=file,http MEM_PROFILE=constrained)
[ "$e" != "$f" ] && ok "unpinned http glon differs between 2000-01-01 ($e) and 2099-12-31 ($f): the check detects __DATE__" \
    || bad "control: unpinned builds are identical ($e): the wrapper does not reach __DATE__"

echo "== default build (no http)"
a=$(hb ""); b=$(hb "$D1" CC="$W"); c=$(hb "$D2" CC="$W")
[ "$a" = "$b" ] && [ "$a" = "$c" ] && ok "make glon (default) is date-independent ($a)" || bad "default: $a / $b / $c"

hb "" > /dev/null   # leave a normal default build
echo "GLON_CONFIG_DATE $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
