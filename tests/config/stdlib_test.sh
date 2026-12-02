#!/bin/sh
# tests/config/stdlib_test.sh -- GPK-2 L3: the promoted shop libraries
# through the native glon command.  For two configurations
#   std-64k   constrained, no features, strings-ext + the text set + block-parse
#   std-full  server-https, file loop, the text set + block-parse + json +
#             file-atomic (the Standard candidate, until the general profile
#             is adopted)
# it builds with make CONFIG=... config-check config-build and checks:
#   - the budget check (code, loader, globals, symbols, sites) is RESULT=ok;
#   - the manifest records every staged library, identical to its source;
#   - each staged library loads on its own, with only the libraries its
#     catalogue entry requires, through ./glon;
#   - functions.glon gives functions.expected through ./glon;
#   - (std-full) the realistic example (examples/standard) reads sales.csv
#     and writes report.json atomically, through ./glon with file grants;
#   - the example's own cost: code, loader, globals, symbols and sites, in
#     server-https and in a scratch copy of the proposed general profile
#     (CODE_CAP 18,432), reported, with the free code left.
# It builds glon twice; run it on the GPK-2 Linux runner
# (make config-stdlib-test).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-stdlib.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
kvv() { awk -F= -v k="$2" '/^[ \t]*#/ { next } $1 == k { sub(/^[^=]*=/, ""); v = $0 } END { print v }' "$1"; }
D=tests/config/stdlib
# The glon command prints each source file's final value unless it is none.
# The shop libraries end with a definition, so loading one as a source prints
# "#[func]" (the modules end with none).  The checks below judge the results
# without those lines; how many there were is reported as a FINDING (L3), for
# review: changing the shared sources or glon.c is not part of L1-L3.
strip() { grep -v '^#\[func\]$'; }
nfunc=0
count() { n=$(grep -c '^#\[func\]$' "$1"); nfunc=$((nfunc + n)); }
# deps NAME: the libraries NAME needs, deepest first (catalogue REQUIRES_LIBS)
deps() {   # (the recursion runs in a subshell: sh functions share variables)
    for r in $(kvv "config/libraries/$1.library" REQUIRES_LIBS); do ( deps "$r" ); echo "$r"; done
}
ordered_deps() { deps "$1" | awk '!s[$0]++'; }
# the libraries glon loads by itself, per build
defaults() {
    d="prelude binding strings"
    case " $1 " in *" file "*|*" http "*|*" task "*) d="$d strings-ext" ;; esac
    case " $1 " in *" file "*) d="$d file file-stream" ;; esac
    case " $1 " in *" loop "*) d="$d loop" ;; esac
    echo "$d"
}

for cf in std-64k std-full; do
    f=$D/$cf.config
    echo "== $cf: $(grep -v '^#' "$f" | tr '\n' ' ')"
    touch glon.c
    if ! make --no-print-directory CONFIG="$f" CONFIG_NO_HOST_CHECKS=1 config-check config-build > "$tmp/$cf-build.log" 2>&1; then
        bad "$cf: config-check config-build failed: $(tail -5 "$tmp/$cf-build.log" | tr '\n' ' ')"; continue
    fi
    bl=$(grep '^BUDGET ' "$tmp/$cf-build.log" | tail -1)
    grep -q '^RESULT=ok' "$tmp/$cf-build.log" && ok "$cf: budget check RESULT=ok: ${bl#BUDGET }" || bad "$cf: budget: $bl"
    grep '^WARN ' "$tmp/$cf-build.log" | sed 's/^/    /'
    m=$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/$cf-build.log" | tail -1)
    caps=$(kvv "$f" CAPABILITIES); libs=$(kvv "$f" LIBRARIES); dl=$(defaults "$caps")
    miss=
    for l in $libs; do
        case " $dl " in *" $l "*) continue ;; esac
        src=$(kvv "config/libraries/$l.library" PATH)
        h=$(sed -n "s|^    output: \\[\"glon-lib/$l.glon\" \"\\([0-9a-f]*\\)\".*|\\1|p" "$m")
        [ -n "$h" ] && [ "$h" = "$(sha256sum "$src" | cut -d' ' -f1)" ] || miss="$miss $l"
    done
    [ -z "$miss" ] && ok "$cf: the manifest records every staged library, identical to its source" || bad "$cf: staged libraries not recorded or different:$miss"

    # each staged library on its own, with only what its catalogue entry
    # requires, and used (smoke.txt): loading alone only defines words
    for l in $libs; do
        case " $dl " in *" $l "*) continue ;; esac
        cond=$(sed -n "s/^$l|//p" $D/smoke.txt)
        [ -n "$cond" ] || { bad "$cf: no smoke use for $l in smoke.txt"; continue; }
        printf '[ s/print either %s [ "ok" ] [ "bad" ] ]\n' "$cond" > "$tmp/use-$l.glon"
        args=; for r in $(ordered_deps "$l"); do case " $dl " in *" $r "*) ;; *) args="$args glon-lib/$r.glon" ;; esac; done
        ./glon $args "glon-lib/$l.glon" "$tmp/use-$l.glon" > "$tmp/one.out" 2>&1; rc=$?
        count "$tmp/one.out"; out=$(strip < "$tmp/one.out")
        [ $rc = 0 ] && [ "$out" = ok ] && ok "$cf: $l works on its own (with:${args:- nothing more})" || bad "$cf: $l alone (with:$args): exit $rc: $(echo "$out" | head -3 | tr '\n' ' ')"
    done
    # and the dependencies matter: strings-text without them does not work
    case " $libs " in *" strings-text "*)
        ./glon glon-lib/strings-text.glon "$tmp/use-strings-text.glon" > "$tmp/neg.out" 2>&1; rc=$?
        count "$tmp/neg.out"
        [ $rc != 0 ] || [ "$(strip < "$tmp/neg.out")" != ok ] && ok "$cf: strings-text without list (and its other dependencies) fails (exit $rc): the declared dependencies are needed" \
          || bad "$cf: strings-text worked without its dependencies" ;;
    esac

    # the validator's estimates against config-check's measurement (the authority)
    est=$(sh scripts/glon-config.sh check --config "$f" --no-host-checks --format=kv)
    mres=; for r in loader:loader_used:LOADER globals:globals:GLOBALS symbols:symbols:SYMBOLS sites:sites:SITES; do
        n=${r%%:*}; rest=${r#*:}; mk=${rest%%:*}; ek=${rest#*:}
        mu=$(echo "$bl" | sed -n "s/.* $mk=\([0-9]*\)\/.*/\1/p"); eu=$(echo "$est" | sed -n "s/^EST_$ek=\([0-9]*\)\/.*/\1/p")
        case $n in
        loader|symbols) lim=$((mu / 50 + 64)); [ -n "$eu" ] && [ "$eu" -ge "$mu" ] && [ $((eu - mu)) -le $lim ] || mres="$mres $n(estimate $eu, measured $mu)" ;;
        *) [ "$eu" = "$mu" ] || mres="$mres $n(estimate $eu, measured $mu)" ;;
        esac
        printf '    %-8s estimate %7s  measured %7s\n' "$n" "$eu" "$mu"
    done
    [ -z "$mres" ] && ok "$cf: estimates match the measurement (globals, sites exactly; loader, symbols at or just above it)" || bad "$cf: estimate vs measured:$mres"

    # the functions script, through ./glon
    if [ $cf = std-64k ]; then pre="glon-lib/strings-ext.glon"; else pre=; fi
    ./glon $pre glon-lib/case.glon glon-lib/block.glon glon-lib/list.glon glon-lib/strings-text.glon glon-lib/numbers.glon glon-lib/block-parse.glon \
        $D/functions.glon > "$tmp/$cf-functions.raw" 2>&1; rc=$?
    count "$tmp/$cf-functions.raw"; strip < "$tmp/$cf-functions.raw" > "$tmp/$cf-functions.out"
    [ $rc = 0 ] && cmp -s "$tmp/$cf-functions.out" $D/functions.expected && ok "$cf: functions.glon through ./glon gives functions.expected (18 results)" \
      || bad "$cf: functions.glon: exit $rc: $(diff "$tmp/$cf-functions.out" $D/functions.expected | head -12 | tr '\n' ' ')"

    if [ $cf = std-full ]; then
        # the realistic example: read sales.csv, write report.json atomically
        w=$tmp/work; mkdir -p "$w"; cp $D/sales.csv "$w/"; : > "$w/report.json"
        out=$(./glon --io-root "$w" --allow-file-read --allow-file-write \
            glon-lib/case.glon glon-lib/block.glon glon-lib/list.glon glon-lib/strings-text.glon glon-lib/numbers.glon \
            glon-lib/block-parse.glon glon-lib/json.glon glon-lib/file-atomic.glon \
            examples/standard/sales-lib.glon examples/standard/sales-main.glon > "$tmp/sales.raw" 2>&1; echo $?); rc=$out
        count "$tmp/sales.raw"; out=$(strip < "$tmp/sales.raw")
        [ $rc = 0 ] && [ "$out" = "wrote report.json: NORTH=2575, SOUTH=450, EAST=175" ] && cmp -s "$w/report.json" $D/report.expected \
          && [ "$(ls "$w" | wc -l | tr -d ' ')" = 2 ] \
          && ok "std-full: the sales example through ./glon: report.json written atomically (no temporary left), as expected" \
          || bad "std-full: sales example: exit $rc: $out; report: $(head -c 200 "$w/report.json"); files: $(ls "$w" | tr '\n' ' ')"

        # the example's own cost (code, loader, globals, symbols, sites)
        hash=$(sed -n 's/^    config-hash: "\(.*\)"/\1/p' "$m"); bp=build/config/$hash/budget_probe
        chain=$(kvv "build/config/$hash/resolved.config" LIB_PATHS)
        measure() {  # measure PROBE LABEL
            "$1" . $chain examples/standard/sales-lib.glon examples/standard/sales-pure.glon > "$tmp/m-$2.txt" 2>&1
            b=$(grep '^LIB path=modules/file-atomic.glon \|^LIB path=demo/shop/parse.glon ' "$tmp/m-$2.txt" | tail -1)
            [ -n "$b" ] || b=$(grep '^LIB ' "$tmp/m-$2.txt" | grep -v examples/standard | tail -1)
            a=$(grep '^LIB path=examples/standard/sales-pure.glon ' "$tmp/m-$2.txt")
            v() { echo "$2" | sed -n "s/.* $1=\\([-0-9]*\\).*/\\1/p"; }
            if [ -n "$a" ] && grep -q '^{"regions":\[{"region":"NORTH"' "$tmp/m-$2.txt"; then
                ok "the example in $2: code +$(( $(v free "$b") - $(v free "$a") )), loader +$(( $(v loader_used "$a") - $(v loader_used "$b") )), globals +$(( $(v globals "$a") - $(v globals "$b") )), symbols +$(( $(v symbols "$a") - $(v symbols "$b") )), sites +$(( $(v sites "$a") - $(v sites "$b") )); code free after it: $(v free "$a")"
            else bad "the example in $2 did not run: $(tail -3 "$tmp/m-$2.txt" | tr '\n' ' ')"; fi
        }
        [ -x "$bp" ] && measure "$bp" server-https || bad "no budget probe for std-full"
        # a scratch copy of the proposed general profile (not adopted: docs/design/GPK-2-STANDARD-PROFILE.md)
        sed -e 's/^NAME=.*/NAME=general/' -e 's/^STATUS=.*/STATUS=provisional/' -e 's/^CODE_CAP=.*/CODE_CAP=18432/' \
            -e 's/^LOADER_CELLS=.*/LOADER_CELLS=200000/' -e 's/^GLOBAL_CAP=.*/GLOBAL_CAP=1024/' profiles/server-https.profile > "$tmp/general.profile"
        if sh scripts/glon-profile.sh "$tmp/general.profile" "$tmp/general" > "$tmp/general.log" 2>&1 \
          && cc -std=c17 -fwrapv -O1 -w -include "$tmp/general/glon_profile.h" -I"$tmp/general" -I. -o "$tmp/probe-general" \
               tests/config/budget_probe.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c "$tmp/general/s1_profile.c" -lm; then
            grep -E '^  (code|main return stack|loader heap)' "$tmp/general/layout.txt" | sed 's/^/    general: /'
            measure "$tmp/probe-general" "general (scratch, CODE_CAP 18432)"
        else bad "scratch general profile: $(tail -3 "$tmp/general.log" | tr '\n' ' ')"; fi
    fi
done
if [ $nfunc -gt 0 ]; then
    echo "  FINDING (L3, for review): loading a shop library as a glon source prints '#[func]' (its final value); $nfunc such lines in the runs above.  The results are correct without them."
fi
echo "GLON_CONFIG_STDLIB $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
