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
# hb ID "ENV..." MAKEARGS...: build glon and print the sha256 (first 16) of
# ./glon, kept as $tmp/glon-ID.  With ENV the compiler is the wrapper, and
# the ENV is part of the CC text: civetweb.o (the one separately compiled
# object; its stamp holds CC and its flags) is recompiled for every case,
# and glon.c is touched so every other source is recompiled with the link.
hb() {
    id=$1; e=$2; shift 2
    touch glon.c
    if [ -n "$e" ]; then set -- CC="env $e sh tests/config/date-cc.sh" "$@"; fi
    if make --no-print-directory glon "$@" > "$tmp/$id.log" 2>&1; then
        cp glon "$tmp/glon-$id"; sha256sum glon | cut -c1-16
    else echo "failed-$id"; echo "  (build $id failed, $tmp/$id.log:)" >&2; tail -5 "$tmp/$id.log" >&2; fi
}
rebuilt() {  # rebuilt ID: the build compiled civetweb.c (for the cases that need it)
    grep -q 'civetweb\.c' "$tmp/$1.log"
}

check() {  # check TAG LABEL MAKEARGS...
    tag=$1; lab=$2; shift 2
    echo "== $lab"
    a=$(hb "$tag-normal" "" "$@")
    if grep -a -q -F "$BD" "$tmp/glon-$tag-normal" 2>/dev/null; then ok "$lab: glon $a carries BUILD_DATE '$BD'"
    else bad "$lab: glon $a does not carry '$BD'"; fi
    b=$(hb "$tag-2000" "$D1" "$@"); c=$(hb "$tag-2099" "$D2" "$@")
    rebuilt "$tag-2000" && rebuilt "$tag-2099" || bad "$lab: civetweb.c was not recompiled for each forced date"
    [ "$a" = "$b" ] && [ "$a" = "$c" ] && ok "$lab: same bytes built 'on' 2000-01-01 and 2099-12-31 ($a)" \
        || bad "$lab: bytes follow the build date: normal $a, 2000 $b, 2099 $c"
    o=$(hb "$tag-unpinned" "GPK2_DROP_BUILD_DATE=1 GPK2_FAKE_DATE=$BDU" "$@")
    rebuilt "$tag-unpinned" || bad "$lab: civetweb.c was not recompiled for the unpinned build"
    [ "$a" = "$o" ] && ok "$lab: the build before the pin, on the commit's UTC date, is identical ($o): only the stamp changed" \
        || bad "$lab: unpinned build on '$BD' gives $o, pinned $a"
}

check direct "direct: make glon MODULES=file,http MEM_PROFILE=constrained" MODULES=file,http MEM_PROFILE=constrained
check config "CONFIG: make CONFIG=config/samples/worlds-base.config glon" CONFIG=config/samples/worlds-base.config

echo "== control: without the pin the date shows"
e=$(hb ctl-2000 "GPK2_DROP_BUILD_DATE=1 $D1" MODULES=file,http MEM_PROFILE=constrained)
f=$(hb ctl-2099 "GPK2_DROP_BUILD_DATE=1 $D2" MODULES=file,http MEM_PROFILE=constrained)
rebuilt ctl-2000 && rebuilt ctl-2099 || bad "control: civetweb.c was not recompiled"
[ "$e" != "$f" ] && ok "unpinned http glon differs between 2000-01-01 ($e) and 2099-12-31 ($f): the check detects __DATE__" \
    || bad "control: unpinned builds are identical ($e): the wrapper does not reach __DATE__"
grep -a -q -F 'Jan  1 2000' "$tmp/glon-ctl-2000" && ok "control: the unpinned glon carries the forced date 'Jan  1 2000'" || bad "control: forced date not found in the binary"

echo "== default build (no http)"
a=$(hb def-normal ""); b=$(hb def-2000 "$D1"); c=$(hb def-2099 "$D2")
[ "$a" = "$b" ] && [ "$a" = "$c" ] && ok "make glon (default) is date-independent ($a)" || bad "default: $a / $b / $c"

hb final "" > /dev/null   # leave a normal default build
echo "GLON_CONFIG_DATE $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
