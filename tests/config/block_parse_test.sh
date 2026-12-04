#!/bin/sh
# tests/config/block_parse_test.sh -- GPK-2 BP1: block-parse
# (demo/shop/parse.glon, staged as glon-lib/block-parse.glon) iterates along
# the input instead of recursing (make config-block-parse-test).
#   1 direct and CONFIG builds give the same glon and core libraries, on the
#     64K map (the text set, no features) and on general (the Standard set,
#     file + loop); the staged library equals its source and the manifest
#     records it; a second CONFIG build gives an identical manifest
#   2 semantics: random cases (gen.py, 40 seeds x 12 cases, two results each)
#     give the same positions and results as the pre-BP1 recursive version
#     (block-parse/parse-r0.glon), through ./glon, on the 64K map
#   3 resource scaling: inputs of 100, 1,000, 10,000 and 100,000 elements,
#     four rules (some, any, some over alt, a zero-width any), on general and
#     on the 64K map: result, return-stack use (the low-water mark), wall
#     time, max RSS, and each outcome classified as OK, a machine stop on the
#     return stack, or a machine stop on the managed heap (the input block
#     could not be built: the stacks were nearly empty); return-stack use is
#     the same at every length.  The pre-BP1 version is run too ("before")
#   4 make glon is unchanged (block-parse is not one of its outputs)
# It builds glon five times; run it on the GPK-2 Linux runner.
# GPK2_BLOCKPARSE_SIZES overrides the input lengths (development only).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-blockparse.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
D=tests/config/block-parse
SRC=demo/shop/parse.glon
SIZES=${GPK2_BLOCKPARSE_SIZES:-100 1000 10000 100000}
nofunc() { grep -v '^#\[func\]$'; }
build() {  # build CONFIG LOG [config-check]
    touch glon.c
    make --no-print-directory CONFIG="$1" CONFIG_NO_HOST_CHECKS=1 ${3:-} config-build > "$2" 2>&1
}
manifest_of() { sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$1" | tail -1; }

# ---- 1 parity, staging, manifest -------------------------------------------
parity() {  # parity LABEL CONFIG MODULES PROFILE
    echo "== 1 $1: direct and CONFIG builds, staging, manifest"
    touch glon.c
    if make --no-print-directory glon MODULES=$3 MEM_PROFILE=$4 > "$tmp/direct.log" 2>&1; then
        od=$(make -s --no-print-directory glon-outputs MODULES=$3 MEM_PROFILE=$4)
        hd=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16); gd=$(sha256sum glon | cut -c1-16)
        if build $2 "$tmp/c1.log" config-check; then
            hc=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16)
            [ "$hd" = "$hc" ] && ok "$1: direct and CONFIG builds: glon $gd, glon + core libraries $hd identical" \
              || bad "$1 parity: direct $gd/$hd, config $(sha256sum glon | cut -c1-16)/$hc"
            cmp -s glon-lib/block-parse.glon $SRC && ok "$1: staged glon-lib/block-parse.glon equals $SRC" || bad "$1: staged block-parse differs from its source"
            grep -q '^RESULT=ok' "$tmp/c1.log" && ok "$1: config-check: $(grep '^BUDGET' "$tmp/c1.log" | tail -1)" || bad "$1: config-check: $(grep -E '^(BUDGET|RESULT|ERROR)' "$tmp/c1.log" | tr '\n' ' ')"
            m=$(manifest_of "$tmp/c1.log"); cp "$m" "$tmp/m1.glon"
            h=$(sed -n 's|^    output: \["glon-lib/block-parse.glon" "\([0-9a-f]*\)".*|\1|p' "$m")
            [ -n "$h" ] && [ "$h" = "$(sha256sum $SRC | cut -d' ' -f1)" ] && ok "$1: the manifest records glon-lib/block-parse.glon ($(echo "$h" | cut -c1-16)), its source's hash" || bad "$1 manifest: block-parse output '$h'"
            if build $2 "$tmp/c2.log" && cmp -s "$tmp/m1.glon" "$(manifest_of "$tmp/c2.log")"; then
                ok "$1: a second CONFIG build gives an identical manifest ($(grep -c '^    output:' "$tmp/m1.glon") outputs)"
            else bad "$1: manifest not reproducible: $(diff "$tmp/m1.glon" "$(manifest_of "$tmp/c2.log")" | head -4 | tr '\n' ' ')"; fi
            return 0
        else bad "$1: CONFIG build failed: $(tail -5 "$tmp/c1.log" | tr '\n' ' ')"; fi
    else bad "$1: direct build failed: $(tail -5 "$tmp/direct.log" | tr '\n' ' ')"; fi
    return 1
}

# ---- 3 scaling ---------------------------------------------------------------
rule_of() {
    case $1 in
    some)   echo "[ some [ x ] ]" ;;
    any)    echo "[ any [ x ] ]" ;;
    alt)    echo "[ some [ alt [ y ] [ x ] ] ]" ;;
    anyopt) echo "[ any [ opt [ y ] ] skip ]" ;;
    esac
}
want_of() { case $2 in anyopt) echo 1 ;; *) echo $1 ;; esac; }
classify() {  # classify OUTFILE N RULE: OK | WRONG | STOP <what>
    if grep -q '^RESULT ' "$1"; then
        [ "$(sed -n 's/^RESULT //p' "$1")" = "$(want_of $2 $3)" ] && echo OK || echo "WRONG $(sed -n 's/^RESULT //p' "$1")"
    else
        dl=$(grep '\[dump\]' "$1" | head -1)
        sp=$(echo "$dl" | sed -n 's/.* SP=\([0-9]*\).*/\1/p'); rp=$(echo "$dl" | sed -n 's/.* RP=\([0-9]*\).*/\1/p')
        if [ -z "$dl" ]; then echo "STOP exit: $(tail -1 "$1" | cut -c1-80)"
        elif [ $((rp - sp)) -lt 512 ]; then echo "STOP return-stack (RP-SP $((rp - sp)))"
        elif ! grep -q '^BUILT$' "$1"; then echo "STOP managed-heap (input not built; RP-SP $((rp - sp)))"
        else echo "STOP other (RP-SP $((rp - sp)))"; fi
    fi
}
scaling() {  # scaling LABEL LIBRARY SIZES...
    lab=$1; lib=$2; shift 2
    for n in "$@"; do for k in some any alt anyopt; do
        # plain print (no string library needed): 777001 = input built, then
        # 777002 result, 777003 return-stack use
        printf 'inp: bp-fill %s %sx\nprint 777001\nrs-reset\nres: parse-seq inp 0 %s 0\nu: rs-used\nprint 777002\nprint res\nprint 777003\nprint u\n' \
            $n "'" "$(rule_of $k)" > "$tmp/s.glon"
        if [ -x /usr/bin/time ]; then /usr/bin/time -f "TIME %e %M" ./glon $lib $D/helpers.glon "$tmp/s.glon" > "$tmp/s.out" 2>&1
        else ./glon $lib $D/helpers.glon "$tmp/s.glon" > "$tmp/s.out" 2>&1; echo "TIME ? n/a" >> "$tmp/s.out"; fi
        awk 'p == 1 { print "RESULT " $0 } p == 2 { print "RSUSED " $0 } { p = 0 } $0 == "777002" { p = 1 } $0 == "777003" { p = 2 } $0 == "777001" { print "BUILT" }' "$tmp/s.out" >> "$tmp/s.out.k"
        cat "$tmp/s.out.k" >> "$tmp/s.out"; : > "$tmp/s.out.k"
        c=$(classify "$tmp/s.out" $n $k)
        t=$(sed -n 's/^TIME \([0-9.?]*\) \([0-9]*\)$/\1 s, max RSS \2 KB/p; s/^TIME \([0-9.?]*\) n\/a$/\1 s/p' "$tmp/s.out")
        u=$(sed -n 's/^RSUSED //p' "$tmp/s.out")
        printf '    %-14s %-6s %6s elements: %-48s return stack used %5s; %s\n' "$lab" "$k" "$n" "$c" "${u:--}" "$t"
        echo "SCALE $lab $k $n $c | rs ${u:--} | $t" >> "$tmp/scale.txt"
    done; done
}
bounded() {  # bounded LABEL: per rule, the same return-stack use at every OK length
    for k in some any alt anyopt; do
        us=$(grep "^SCALE $1 $k [0-9]* OK " "$tmp/scale.txt" | sed 's/.*| rs \([0-9]*\) |.*/\1/' | sort -u)
        nu=$(echo "$us" | grep -c .)
        [ "$nu" = 1 ] && ok "$1 $k: return-stack use $us cells at every length that ran" || bad "$1 $k: return-stack use varies: $(echo $us)"
    done
    rsx=$(grep -c "^SCALE $1 .* STOP return-stack" "$tmp/scale.txt")
    [ "$rsx" = 0 ] && ok "$1: no return-stack exhaustion at any length" || bad "$1: $rsx return-stack stops"
    wr=$(grep -c "^SCALE $1 .* WRONG" "$tmp/scale.txt")
    [ "$wr" = 0 ] && ok "$1: every result that ran is the expected position" || bad "$1: $wr wrong results"
}

# 64K map: the text set (no features)
if parity "64K text set" tests/config/stdlib/std-64k.config "" constrained; then
    echo "== 2 semantics against the pre-BP1 version (64K map, ./glon)"
    tot=0; dif=; stops=
    for seed in $(seq 1 40); do
        python3 -I $D/gen.py $seed 12 > "$tmp/case.glon"
        ./glon $D/parse-r0.glon "$tmp/case.glon" 2>&1 | nofunc > "$tmp/old.out"
        ./glon glon-lib/block-parse.glon "$tmp/case.glon" 2>&1 | nofunc > "$tmp/new.out"
        grep -q 'dump\|rror' "$tmp/old.out" "$tmp/new.out" && stops="$stops $seed"
        tot=$((tot + $(wc -l < "$tmp/old.out"))); cmp -s "$tmp/old.out" "$tmp/new.out" || dif="$dif $seed"
    done
    [ -z "$dif" ] && [ -z "$stops" ] && [ $tot = 960 ] && ok "960 results (480 parse-seq positions, 480 parse results) identical to the pre-BP1 version" \
      || bad "semantics: $tot results; differing seeds:${dif:- none}; stops or errors:${stops:- none}"
    echo "== 3 resource scaling: 64K map"
    scaling 64K glon-lib/block-parse.glon $SIZES
    scaling 64K-pre-BP1 $D/parse-r0.glon $(for n in 10 50 $SIZES; do [ $n -le 100 ] && echo $n; done)
    bounded 64K
    for n in $SIZES; do [ $n -le 1000 ] || continue
        c=$(grep -c "^SCALE 64K [a-z]* $n OK " "$tmp/scale.txt"); [ "$c" = 4 ] && ok "64K: the four rules parse $n elements" || bad "64K at $n: $c of 4"
    done
    hs=$(grep -E "^SCALE 64K [a-z]+ [0-9]+ STOP" "$tmp/scale.txt" | grep -vc 'managed-heap')
    [ "$hs" = 0 ] && ok "64K: every stop is managed-heap exhaustion while building the input (never the parse's return stack)" || bad "64K: $hs stops other than the input's heap"
fi
# general: the Standard set (file + loop)
if parity "general Standard set" tests/config/stdlib/std-general.config file,loop general; then
    echo "== 3 resource scaling: general"
    scaling general glon-lib/block-parse.glon $SIZES
    scaling general-pre-BP1 $D/parse-r0.glon 10 50 100 1000
    bounded general
    c=$(grep -c "^SCALE general [a-z]* [0-9]* OK " "$tmp/scale.txt"); w=$(( $(echo $SIZES | wc -w) * 4 ))
    [ "$c" = $w ] && ok "general: all $w runs (4 rules x $(echo $SIZES | wc -w) lengths) parse" || bad "general: $c of $w runs parsed"
    pr=$(grep -E '^SCALE general-pre-BP1 some 100 ' "$tmp/scale.txt" | cut -d'|' -f1)
    case $pr in *"STOP return-stack"*) ok "before BP1, some over 100 elements stopped the machine on the return stack (the defect fixed)" ;;
        *) bad "pre-BP1 at 100 elements did not stop on the return stack: $pr" ;; esac
fi

# ---- 4 the default build ---------------------------------------------------------
echo "== 4 the default build"
make --no-print-directory glon > "$tmp/def.log" 2>&1 || bad "default build failed"
[ "$(make -s --no-print-directory glon-outputs)" = "glon glon-lib/binding.glon glon-lib/prelude.glon glon-lib/strings-ext.glon glon-lib/strings.glon" ] \
  && grep -q '^MEM_PROFILE ?= constrained$' Makefile && ok "make glon: profile constrained, outputs unchanged (block-parse is not among them)" || bad "default outputs or profile changed"

[ -n "${GPK2_BLOCKPARSE_OUT:-}" ] && mkdir -p "$GPK2_BLOCKPARSE_OUT" && cp "$tmp/scale.txt" "$GPK2_BLOCKPARSE_OUT/" 2>/dev/null
echo "GLON_CONFIG_BLOCK_PARSE $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
