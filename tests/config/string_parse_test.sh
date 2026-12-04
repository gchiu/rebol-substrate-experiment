#!/bin/sh
# tests/config/string_parse_test.sh -- GPK-2 PA1: the experimental string-parse
# library (experiments/glon-parse-r2/parse.glon, staged as
# glon-lib/string-parse.glon) through the native glon command
# (make config-string-parse-test).
#   1 direct and CONFIG builds (general, file + loop) give the same glon and
#     core libraries; the staged library equals its source and is in the
#     manifest; a second CONFIG build gives an identical manifest
#   2 semantics: the 151 checks of experiments/glon-parse-r2 (13 groups) on
#     the 64K map (loop + strings-ext only) and on general
#   3 bounded recursion: nine rule shapes nested 0..40 deep, called from the
#     top level and from 20 levels of the script's own recursion: every depth
#     either matches or raises the catchable SIN! parse too-deep (the deepest
#     match per shape is reported); no machine stop
#   4 resource scaling: inputs of 100, 1,000, 10,000 and 100,000 characters
#     read from files, four rules (charset, thru, copy, a named rule of ten
#     alternatives), on general (-O2) and on the 64K map: result, wall time,
#     max RSS, and each outcome classified as OK, a clean error, or a machine
#     stop (return stack, or another limit: the 64K managed heap); the lowest
#     free return stack seen at a rule check is the same for every length
#   5 without loop the library does not load silently; make glon is unchanged
# It builds glon six times; run it on the GPK-2 Linux runner.
# GPK2_STRPARSE_SIZES overrides the input lengths (development only: the
# acceptance run uses all four).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-strparse.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
D=tests/config/string-parse
P=experiments/glon-parse-r2
SRC=$P/parse.glon
nofunc() { grep -v '^#\[func\]$'; }
build() {  # build CONFIG LOG [config-check]: a CONFIG build, logged
    touch glon.c
    make --no-print-directory CONFIG="$1" CONFIG_NO_HOST_CHECKS=1 ${3:-} config-build > "$2" 2>&1
}
manifest_of() { sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$1" | tail -1; }

# ---- 1 parity, staging, manifest -------------------------------------------
echo "== 1 direct and CONFIG builds (general, file + loop), staging, manifest"
C=$D/sp-general.config
touch glon.c
if make --no-print-directory glon MODULES=file,loop MEM_PROFILE=general > "$tmp/direct.log" 2>&1; then
    od=$(make -s --no-print-directory glon-outputs MODULES=file,loop MEM_PROFILE=general)
    hd=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16); gd=$(sha256sum glon | cut -c1-16)
    if build $C "$tmp/c1.log" config-check; then
        hc=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16)
        [ "$hd" = "$hc" ] && ok "direct and CONFIG builds: glon $gd, glon + core libraries $hd identical" \
          || bad "parity: direct $gd/$hd, config $(sha256sum glon | cut -c1-16)/$hc"
        cmp -s glon-lib/string-parse.glon $SRC && ok "staged glon-lib/string-parse.glon equals $SRC" || bad "staged string-parse differs from its source"
        grep -q '^RESULT=ok' "$tmp/c1.log" && ok "config-check: $(grep '^BUDGET' "$tmp/c1.log" | tail -1)" || bad "config-check: $(grep -E '^(BUDGET|RESULT|ERROR)' "$tmp/c1.log" | tr '\n' ' ')"
        sh scripts/glon-config.sh check --config $C --no-host-checks --format=kv | grep -q "^WARN rule=experimental library=string-parse " \
          && ok "the validator warns that string-parse is experimental" || bad "no experimental warning"
        m=$(manifest_of "$tmp/c1.log"); cp "$m" "$tmp/m1.glon"
        h=$(sed -n 's|^    output: \["glon-lib/string-parse.glon" "\([0-9a-f]*\)".*|\1|p' "$m")
        [ -n "$h" ] && [ "$h" = "$(sha256sum $SRC | cut -d' ' -f1)" ] && ok "the manifest records glon-lib/string-parse.glon ($(echo "$h" | cut -c1-16)), its source's hash" || bad "manifest: string-parse output '$h'"
        if build $C "$tmp/c2.log" && cmp -s "$tmp/m1.glon" "$(manifest_of "$tmp/c2.log")"; then
            ok "a second CONFIG build gives an identical manifest ($(grep -c '^    output:' "$tmp/m1.glon") outputs; record: $(sed -n 's/^    record: "\(.*\)"/\1/p' "$tmp/m1.glon"))"
        else bad "manifest not reproducible: $(diff "$tmp/m1.glon" "$(manifest_of "$tmp/c2.log")" | head -4 | tr '\n' ' ')"; fi
    else bad "CONFIG build failed: $(tail -5 "$tmp/c1.log" | tr '\n' ' ')"; fi
else bad "direct build failed: $(tail -5 "$tmp/direct.log" | tr '\n' ' ')"; fi

# ---- 2 semantics -----------------------------------------------------------
semantics() {  # semantics LABEL PRE...: the 13 groups through ./glon
    lab=$1; shift
    tot=0; failg=
    for g in a b c d1 d2 e f1 f2 g h i1 i2 j; do
        ./glon "$@" glon-lib/string-parse.glon $P/parse-test-common.glon $P/parse-tests-$g.glon > "$tmp/g.raw" 2>&1; rc=$?
        nofunc < "$tmp/g.raw" > "$tmp/g.out"
        if [ $rc = 0 ] && grep -q '^glon-parse-r2: .* passed$' "$tmp/g.out"; then
            n=$(grep -B2 '^glon-parse-r2:' "$tmp/g.out" | head -1); tot=$((tot + n))
        else failg="$failg $g"; sed 's/^/      /' "$tmp/g.out" | tail -4; fi
    done
    [ -z "$failg" ] && [ $tot = 151 ] && ok "$lab: the 151 checks pass (13 groups)" || bad "$lab: $tot checks passed; failed groups:$failg"
}

# ---- 3 bounded recursion ----------------------------------------------------
SHAPES="parens some opt copy bounded exact any seq-nest manyalts"
shape_header() {  # shape_header SHAPE USER > file
    q="'"
    case $1 in
    parens)   r="${q}n reduce [ \"(\" ${q}n \")\" 0 \"x\" ]"; pre='('; core=x; suf=')' ;;
    some)     r="${q}n reduce [ \"a\" 0 reduce [ \"(\" reduce [ 1 ${q}n ] \")\" ] ]"; pre='('; core=a; suf=')' ;;
    opt)      r="${q}n reduce [ \"(\" reduce [ 3 ${q}n ] \")\" ]"; pre='('; core=; suf=')' ;;
    copy)     r="${q}n reduce [ \"(\" reduce [ 9 ${q}v reduce [ 3 ${q}n ] ] \")\" ]"; pre='('; core=; suf=')' ;;
    bounded)  r="${q}n reduce [ \"(\" reduce [ 21 0 1 ${q}n ] \")\" ]"; pre='('; core=; suf=')' ;;
    exact)    r="${q}n reduce [ \"a\" 0 reduce [ \"(\" reduce [ 20 1 ${q}n ] \")\" ] ]"; pre='('; core=a; suf=')' ;;
    any)      r="${q}n reduce [ \"(\" reduce [ 2 ${q}n ] \")\" ]"; pre='('; core=; suf=')' ;;
    seq-nest) r="${q}n reduce [ \"a\" 0 reduce [ \"(\" reduce [ \"b\" ${q}n ] \")\" ] ]"; pre='(b'; core=a; suf=')' ;;
    manyalts) r="${q}n reduce [ \"q\" 0 \"r\" 0 \"s\" 0 \"t\" 0 \"a\" 0 reduce [ \"w\" 0 \"(\" reduce [ 1 ${q}n ] \")\" ] ]"; pre='('; core=a; suf=')' ;;
    esac
    # an empty core matches from depth 1 ("()"), the others from depth 0
    printf 'nb/r: reduce [ %s ]\nnb/pre: "%s"\nnb/core: "%s"\nnb/suf: "%s"\nnb/min: %s\nnb/max: 40\nnb/user: %s\n' "$r" "$pre" "$core" "$suf" "$( [ -n "$core" ] && echo 0 || echo 1)" "$2"
}
nesting() {  # nesting LABEL PRE...
    lab=$1; shift
    summary=; problems=
    for sh in $SHAPES; do for u in 0 20; do
        shape_header $sh $u > "$tmp/h.glon"
        ./glon "$@" glon-lib/string-parse.glon "$tmp/h.glon" $D/nest-body.glon > "$tmp/n.raw" 2>&1; rc=$?
        nofunc < "$tmp/n.raw" > "$tmp/n.out"
        deep=-1; seen_deep=0; other=
        while read -r tag d res; do
            [ "$tag" = N ] || continue
            case $res in
            1) [ $seen_deep = 0 ] && deep=$d || other="$other $d:match-after-too-deep" ;;
            too-deep) seen_deep=1 ;;
            *) other="$other $d:$res" ;;
            esac
        done < "$tmp/n.out"
        if [ $rc != 0 ] || ! grep -q '^NEST-DONE$' "$tmp/n.out"; then
            problems="$problems $sh/user$u:machine-stop(exit $rc: $(grep '\[dump\]' "$tmp/n.out" | head -1))"
        elif [ -n "$other" ] || [ $seen_deep = 0 ]; then
            problems="$problems $sh/user$u:$other$( [ $seen_deep = 0 ] && echo ' no too-deep by 40')"
        fi
        summary="$summary $sh${u#0}=$deep"
    done; done
    [ -z "$problems" ] && ok "$lab: every depth up to 40 of 9 shapes, from the top level and from 20 levels of recursion, matches or raises parse too-deep; no machine stop" \
      || bad "$lab nesting:$problems"
    echo "    deepest match per shape (shape=top-level, shape20=under 20 levels of recursion):$summary"
}

echo "== 2-3 semantics and bounded recursion: 64K map (loop + strings-ext)"
if build $D/sp-64k.config "$tmp/b64.log" config-check; then
    grep -q '^RESULT=ok' "$tmp/b64.log" && ok "64K config-check: $(grep '^BUDGET' "$tmp/b64.log" | tail -1)" || bad "64K config-check: $(grep -E '^(BUDGET|RESULT|ERROR)' "$tmp/b64.log" | tr '\n' ' ')"
    semantics "64K map" glon-lib/strings-ext.glon
    nesting "64K map" glon-lib/strings-ext.glon
else bad "64K build failed: $(tail -5 "$tmp/b64.log" | tr '\n' ' ')"; fi
echo "== 2-3 semantics and bounded recursion: general (file + loop)"
if build $C "$tmp/bgen.log"; then
    semantics "general"
    nesting "general"
else bad "general build failed: $(tail -5 "$tmp/bgen.log" | tr '\n' ' ')"; fi

# ---- 4 resource scaling -----------------------------------------------------
SIZES=${GPK2_STRPARSE_SIZES:-100 1000 10000 100000}
W=$tmp/work; mkdir -p "$W"
for n in $SIZES; do
    head -c $((n - 1)) /dev/zero | tr '\0' 7 > "$W/in-$n.txt"; printf 9 >> "$W/in-$n.txt"
done
# an instrumented copy: the lowest free return stack seen at a rule check
sed 's/^p\/rule: func \[rules src rule pos all case depth\] \[$/&\n    p-dbg: p\/rs-free  either < p-dbg p\/dbg-min [ p\/dbg-min: p-dbg ] [ none ]/' $SRC > "$tmp/parse-instr.glon"
grep -q 'p/dbg-min: p-dbg' "$tmp/parse-instr.glon" || bad "could not instrument p/rule"
rule_of() {
    case $1 in
    charset) echo 'p/parse none text reduce [ 1 reduce [ 8 "09" ] ]' ;;
    thru)    echo 'p/parse none text reduce [ reduce [ 6 "9" ] ]' ;;
    copy)    echo "either = 1 p/parse none text reduce [ reduce [ 9 'v reduce [ 2 reduce [ 8 \"09\" ] ] ] ] [ either = s/length p/cap-get 'v p/captures s/length text [ 1 ] [ 0 ] ] [ 0 ]" ;;
    named)   echo "p/parse reduce [ 'digit reduce [ \"0\" 0 \"1\" 0 \"2\" 0 \"3\" 0 \"4\" 0 \"5\" 0 \"6\" 0 \"7\" 0 \"8\" 0 \"9\" ] ] text reduce [ 1 'digit ]" ;;
    esac
}
scale_script() {  # scale_script N RULE > file
    printf 'p/dbg-min: 999999\nfile/max-bytes: 200000\nfile/read "in-%s.txt"\n    func [text] [\n        x: judge [ %s ]\n        s/print s/+ "LEN " s/from-int s/length text\n        s/print s/+ "RESULT " either sin? x [ either = sin-id x %stoo-deep [ "too-deep" ] [ "sin" ] ] [ s/from-int x ]\n        s/print s/+ "MINFREE " s/from-int p/dbg-min\n    ]\n    func [e] [ s/print "IOERROR" ]\n' "$1" "$(rule_of "$2")" "'"
}
classify() {  # classify OUTFILE RC: OK | CLEAN <what> | STOP <what>
    if grep -q '^RESULT 1$' "$1"; then echo OK
    elif grep -q '^RESULT \|^IOERROR$' "$1"; then echo "CLEAN $(grep -E '^(RESULT|IOERROR)' "$1" | head -1)"
    else
        dl=$(grep '\[dump\]' "$1" | head -1)
        sp=$(echo "$dl" | sed -n 's/.* SP=\([0-9]*\).*/\1/p'); rp=$(echo "$dl" | sed -n 's/.* RP=\([0-9]*\).*/\1/p')
        if [ -n "$sp" ] && [ -n "$rp" ] && [ $((rp - sp)) -lt 512 ]; then echo "STOP return-stack (RP-SP $((rp - sp)))"
        elif [ -n "$dl" ]; then echo "STOP other-limit (RP-SP $((rp - sp)); managed heap or loader)"
        else echo "STOP exit $2: $(tail -1 "$1" | cut -c1-80)"; fi
    fi
}
scaling() {  # scaling LABEL SIZES...
    lab=$1; shift
    rsfail=; minfree=
    for n in "$@"; do for k in charset thru copy named; do
        scale_script $n $k > "$W/s.glon"
        if [ -x /usr/bin/time ]; then
            ( cd "$W" && /usr/bin/time -f "TIME %e %M" "$OLDPWD/glon" --io-root . --allow-file-read "$tmp/parse-instr.glon" s.glon ) > "$tmp/s.out" 2>&1; rc=$?
        else
            t0=$(date +%s.%N)
            ( cd "$W" && "$OLDPWD/glon" --io-root . --allow-file-read "$tmp/parse-instr.glon" s.glon ) > "$tmp/s.out" 2>&1; rc=$?
            echo "TIME $(echo "$(date +%s.%N) - $t0" | bc 2>/dev/null || echo '?') n/a" >> "$tmp/s.out"
        fi
        c=$(classify "$tmp/s.out" $rc)
        t=$(sed -n 's/^TIME \([0-9.?]*\) \([0-9]*\)$/\1 s, max RSS \2 KB/p; s/^TIME \([0-9.?]*\) n\/a$/\1 s, max RSS n\/a/p' "$tmp/s.out")
        mf=$(sed -n 's/^MINFREE //p' "$tmp/s.out")
        printf '    %-8s %-7s %6s chars: %-40s %s; lowest free return stack %s\n' "$lab" "$k" "$n" "$c" "$t" "${mf:--}"
        case $c in "STOP return-stack"*) rsfail="$rsfail $k/$n" ;; esac
        [ "$c" = OK ] && [ $k = charset ] && minfree="$minfree $mf"
        echo "SCALE $lab $k $n $c | $t | minfree ${mf:--}" >> "$tmp/scale.txt"
    done; done
    [ -z "$rsfail" ] && ok "$lab: no return-stack exhaustion at any input length" || bad "$lab: return-stack exhaustion:$rsfail"
    u=$(echo $minfree | tr ' ' '\n' | sort -u | wc -l | tr -d ' ')
    [ -n "$minfree" ] && [ "$u" = 1 ] && ok "$lab: the lowest free return stack at a rule check is the same for every length ($(echo $minfree | cut -d' ' -f1) cells): stack use does not grow with input" \
      || bad "$lab: lowest free return stack varies with length:$minfree"
}
echo "== 4 resource scaling: general, -O2 (file + loop)"
if build $D/sp-general-o2.config "$tmp/bo2.log"; then
    scaling general $SIZES
    want=$(( $(echo $SIZES | wc -w) * 4 ))
    nok=$(grep -c '^SCALE general .* OK |' "$tmp/scale.txt")
    [ "$nok" = $want ] && ok "general: all $want runs (4 rules x $(echo $SIZES | wc -w) lengths) match" || bad "general: $nok of $want runs matched"
else bad "general -O2 build failed: $(tail -5 "$tmp/bo2.log" | tr '\n' ' ')"; fi
echo "== 4 resource scaling: 64K map (file + loop), default flags"
if build $D/sp-64k-file.config "$tmp/b64f.log"; then
    scaling 64K $SIZES
    for n in $(for n in $SIZES; do [ $n -le 1000 ] && echo $n; done); do
        nok=$(grep -c "^SCALE 64K [a-z]* $n OK |" "$tmp/scale.txt")
        [ "$nok" = 4 ] && ok "64K: the four rules match at $n characters" || bad "64K at $n: $nok of 4 matched"
    done
    echo "    64K at 10,000 and 100,000 characters: $(grep -E '^SCALE 64K [a-z]+ (10000|100000) ' "$tmp/scale.txt" | cut -d'|' -f1 | sed 's/^SCALE 64K //' | sort -u | tr '\n' ';')"
else bad "64K file build failed: $(tail -5 "$tmp/b64f.log" | tr '\n' ' ')"; fi

# ---- 5 without loop; the default build --------------------------------------
echo "== 5 without loop; the default build"
make --no-print-directory glon MODULES= > "$tmp/def.log" 2>&1 || bad "default build failed"
printf 's/print either = 1 p/parse none "ab" reduce [ "a" "b" ] [ "PARSED" ] [ "NO" ]\n' > "$tmp/use.glon"
./glon glon-lib/strings-ext.glon $SRC "$tmp/use.glon" > "$tmp/noloop.out" 2>&1; rc=$?
if grep -q '^PARSED$' "$tmp/noloop.out"; then bad "string-parse worked without loop (exit $rc)"
else ok "without loop.glon, string-parse does not work (exit $rc: $(nofunc < "$tmp/noloop.out" | head -2 | tr '\n' ' ' | cut -c1-120))"; fi
[ "$(make -s --no-print-directory glon-outputs)" = "glon glon-lib/binding.glon glon-lib/prelude.glon glon-lib/strings-ext.glon glon-lib/strings.glon" ] \
  && grep -q '^MEM_PROFILE ?= constrained$' Makefile && ok "make glon: the default profile is still constrained and its outputs are unchanged" || bad "default outputs or profile changed"

[ -n "${GPK2_STRPARSE_OUT:-}" ] && mkdir -p "$GPK2_STRPARSE_OUT" && cp "$tmp/scale.txt" "$GPK2_STRPARSE_OUT/" 2>/dev/null
echo "GLON_CONFIG_STRING_PARSE $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
