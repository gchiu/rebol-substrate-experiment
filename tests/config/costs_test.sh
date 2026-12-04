#!/bin/sh
# tests/config/costs_test.sh -- GPK-2 C4: the catalogue's measured costs are
# true.  For the 64K map (constrained), desktop-4m, large, server-https and
# general (GPK-2 P1)
# it builds tests/config/budget_probe.c with the profile and checks the
# runtime size against config/runtime.conf and, for every library in
# config/libraries, its code cost loaded after the core libraries and its
# REQUIRES_LIBS (a library that cannot fit a profile must fail to load there,
# as the validator says).  Each library's loader, globals, symbols and sites
# deltas (COST_LOADER ...) and every profile's capacities and base use
# (config/capacity.conf) are checked too.
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-costs.XXXXXX")
kvv() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); print; exit }' "$1"; }
pass=0; fail=0
core="jupyter/prelude.glon demo/shop/binding.glon demo/shop/strings.glon"
for p in constrained desktop-4m large server-https general; do
    if [ $p = constrained ]; then inc=; src=s1.c
    else make -s "build/profile/$p/glon_profile.h" MEM_PROFILE=$p >/dev/null 2>&1; inc="-include build/profile/$p/glon_profile.h"; src=build/profile/$p/s1_profile.c; fi
    cc -std=c17 -fwrapv -O1 -w $inc -I. -o "$tmp/probe-$p" tests/config/budget_probe.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c $src -lm || { echo "  FAIL: probe for $p"; fail=$((fail + 1)); continue; }
    rt=$("$tmp/probe-$p" . | sed -n 's/^RUNTIME code=\([0-9]*\).*/\1/p')
    if [ "$(kvv profiles/$p.profile MEM_CELLS)" = 65536 ]; then want=$(kvv config/runtime.conf RUNTIME_CODE_MAP64K); else want=$(kvv config/runtime.conf RUNTIME_CODE_MAP); fi
    [ "$rt" = "$want" ] && { echo "  ok: $p runtime $rt"; pass=$((pass + 1)); } || { echo "  FAIL: $p runtime $rt, catalogue $want"; fail=$((fail + 1)); }
    for f in config/libraries/*.library; do
        n=$(kvv "$f" NAME); path=$(kvv "$f" PATH); cost=$(kvv "$f" COST_CODE)
        pre=; for r in $(kvv "$f" REQUIRES_LIBS); do
            for r2 in $(kvv config/libraries/$r.library REQUIRES_LIBS); do pre="$pre $(kvv config/libraries/$r2.library PATH)"; done
            pre="$pre $(kvv config/libraries/$r.library PATH)"; done
        chain=; for x in $core $pre $path; do case " $chain " in *" $x "*) ;; *) chain="$chain $x" ;; esac; done
        out=$("$tmp/probe-$p" . $chain 2>&1); line=$(echo "$out" | grep "^LIB path=$path ")
        fits=$(sh scripts/glon-config.sh check --profile $p --libraries "$(echo $pre | tr ' ' '\n' | while read -r q; do [ -n "$q" ] && echo "$q"; done | tr '\n' ' ') $path" --no-host-checks --format=kv 2>/dev/null | sed -n 's/^RESULT=//p')
        prev=$(echo "$out" | grep -E '^(START|LIB) ' | grep -B1 "^LIB path=$path " | head -1)
        case $line in
        *" ok=1 "*) d=$(echo "$line" | sed -n 's/.* code=+\([0-9]*\).*/\1/p')
            # the other capacities (validator correction): the deltas this library adds
            other=; for k in loader_used:COST_LOADER globals:COST_GLOBALS symbols:COST_SYMBOLS sites:COST_SITES; do
                a=$(echo "$line" | sed -n "s/.* ${k%%:*}=\([0-9]*\).*/\1/p"); b=$(echo "$prev" | sed -n "s/.* ${k%%:*}=\([0-9]*\).*/\1/p")
                want=$(kvv "$f" ${k#*:}); [ "$((a - b))" = "$want" ] || other="$other ${k#*:}=$((a - b))(catalogue $want)"
            done
            if [ "$d" = "$cost" ] && [ "$fits" = ok ] && [ -z "$other" ]; then echo "  ok: $p $n +$d code, loader/globals/symbols/sites as catalogued"; pass=$((pass + 1))
            else echo "  FAIL: $p $n +$d (catalogue $cost; validator $fits)$other"; fail=$((fail + 1)); fi ;;
        *) if [ "$fits" = error ]; then echo "  ok: $p $n does not fit (validator agrees)"; pass=$((pass + 1))
           else echo "  FAIL: $p $n failed to load but the validator accepts it: $(echo "$out" | tail -1)"; fail=$((fail + 1)); fi ;;
        esac
    done
done
# config/capacity.conf: every profile's measured loader capacity and base use
cap=config/capacity.conf
for pf in profiles/*.profile; do
    p=$(kvv "$pf" NAME)
    if [ "$(kvv "$pf" MEM_CELLS)" = 65536 ] && [ $p = constrained ]; then inc=; src=s1.c
    else make -s "build/profile/$p/glon_profile.h" MEM_PROFILE=$p >/dev/null 2>&1; inc="-include build/profile/$p/glon_profile.h"; src=build/profile/$p/s1_profile.c; fi
    cc -std=c17 -fwrapv -O1 -w $inc -I. -o "$tmp/cap-$p" tests/config/budget_probe.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c $src -lm || { echo "  FAIL: probe for $p"; fail=$((fail + 1)); continue; }
    o=$("$tmp/cap-$p" .); r=$(echo "$o" | grep '^RUNTIME '); st=$(echo "$o" | grep '^START ')
    g() { echo "$2" | sed -n "s/.* $1=\([0-9]*\).*/\1/p"; }
    got="cap_loader=$(g loader_cap "$r") base_loader=$(g loader_used "$st") base_globals=$(g globals "$st") base_symbols=$(g symbols "$st") base_sites=$(g sites "$st") globals_cap=$(g globals_cap "$r") symbols_cap=$(g symbols_cap "$r") sites_cap=$(g sites_cap "$r")"
    want="cap_loader=$(kvv $cap CAP_LOADER_$p) base_loader=$(kvv $cap BASE_LOADER_$p) base_globals=$(kvv $cap BASE_GLOBALS) base_symbols=$(kvv $cap BASE_SYMBOLS) base_sites=$(kvv $cap BASE_SITES) globals_cap=$(kvv "$pf" GLOBAL_CAP) symbols_cap=$(kvv "$pf" SYM_CAP) sites_cap=$(kvv "$pf" SITE_CAP)"
    [ "$got" = "$want" ] && { echo "  ok: capacity $p: $got"; pass=$((pass + 1)); } || { echo "  FAIL: capacity $p: measured $got; catalogue $want"; fail=$((fail + 1)); }
done
echo "GLON_CONFIG_COSTS $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
