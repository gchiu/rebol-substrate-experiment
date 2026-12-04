#!/bin/sh
# tests/config/general_profile_test.sh -- GPK-2 P1: the general memory profile
# (profiles/general.profile; make config-general-test).
#   1 layout: the approved capacities (code 18,432, managed 1,048,576, loader
#     200,000, globals 1,024, symbols 2,048, sites 1,024, 3 task slots) and the
#     frozen RS_INIT/HEAP_BASE, from scripts/glon-profile.sh
#   2 code region and recursion: code limit 18,176, the deepest lim/sum and a
#     clean fail-stop one level deeper (code_capacity.sh)
#   3 common.glon identical to the 64K reference; limits.glon stops cleanly
#     (common_check.sh)
#   4 function sites: 1,024, refused cleanly beyond (site_capacity_test)
#   5 collector: the M1 large-heap suite (m1-large-test) and the allocator /
#     closure / interior differentials (mem-diff), at 1M managed cells
#   6 the GLON-LIB-1 list and text checks (lib1)
#   7 loops in tasks: TASK-ITER-1's loop tests (the task slots exist; the task
#     capability is still selected separately)
#   8 a direct build (MODULES=file,loop MEM_PROFILE=general) and the CONFIG
#     build of tests/config/stdlib/std-general.config give the same glon and
#     core libraries, the staged libraries equal their sources, and two CONFIG
#     builds give the same manifest
#   9 the default build is unchanged (make glon is constrained; its outputs)
# It builds glon and several test programs: run it on the GPK-2 Linux runner.
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-general.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
step() {  # step LABEL COMMAND...: run, keep the log, pass on exit 0
    lab=$1; shift
    if "$@" > "$tmp/step.log" 2>&1; then ok "$lab"; else bad "$lab: $(tail -6 "$tmp/step.log" | tr '\n' ' ')"; fi
    grep -E '^  (ok|FAIL)|PASS|FAIL|recursion limit' "$tmp/step.log" | grep -i -E 'general|PASS|FAIL' | head -8 | sed 's/^/      /'
}

echo "== 1 layout"
sh scripts/glon-profile.sh profiles/general.profile "$tmp/prof" > "$tmp/prof.log" 2>&1 || bad "glon-profile.sh: $(tail -3 "$tmp/prof.log")"
L=$tmp/prof/layout.txt
row() { awk -v r="$1" 'index($0, r) == 3 { print $(NF - 2), $(NF - 1), $NF }' "$L"; }
[ "$(row 'code (limit DS-256)')" = "256 18176 17920" ] && [ "$(row 'main return stack')" = "18432 24576 6144" ] \
  && [ "$(row 'fixed runtime state')" = "24576 32768 8192" ] && [ "$(row 'managed heap' | cut -d' ' -f1,3)" = "32768 1048576" ] \
  && [ "$(row 'loader heap' | cut -d' ' -f3)" = 200000 ] && [ "$(row 'function-site table' | cut -d' ' -f3)" = 1024 ] \
  && grep -q 'M1 task arena (3 x 3400)' "$L" && grep -q 'globals 1024, symbols 2048, hash radix 1024, function sites 1024' "$L" \
  && grep -q '1334128 cells' "$L" \
  && ok "general: code 18,432 (limit 18,176), return stack 6,144, managed 1,048,576, loader 200,000, 1,024 globals, 2,048 symbols, 1,024 sites, 3 task slots, 1,334,128 cells; frozen 24,576/32,768" \
  || bad "layout: $(cat "$L")"

echo "== 2-4 code region, recursion, common behaviour, sites"
step "code capacity and recursion (code_capacity.sh)" env PROFILES=general sh tests/core-v2/code_capacity.sh
step "common.glon identical to constrained; limits.glon stops cleanly (common_check.sh)" env PROFILES=general sh tests/core-c2/common_check.sh
step "function-site capacity (site_capacity_test)" make --no-print-directory site-capacity-one MEM_PROFILE=general

echo "== 5 collector at 1M managed cells"
step "M1 large-heap suite (m1-large-test)" make --no-print-directory m1-large-test MEM_PROFILE=general
step "allocator / closure / interior differentials (mem-diff)" make --no-print-directory mem-diff-test MEM_DIFF_PROFILES=general

echo "== 6-7 libraries and loops"
step "GLON-LIB-1 list and text checks (lib1)" make --no-print-directory lib1-test LIB1_PROFILES=general
step "TASK-ITER-1 loops, in and out of tasks (task-iter)" make --no-print-directory task-iter-test TASK_ITER_PROFILES=general

echo "== 8 direct and CONFIG builds, manifests"
C=tests/config/stdlib/std-general.config
touch glon.c
if make --no-print-directory glon MODULES=file,loop MEM_PROFILE=general > "$tmp/direct.log" 2>&1; then
    od=$(make -s --no-print-directory glon-outputs MODULES=file,loop MEM_PROFILE=general)
    hd=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16); gd=$(sha256sum glon | cut -c1-16)
    touch glon.c
    if make --no-print-directory CONFIG=$C CONFIG_NO_HOST_CHECKS=1 config-check config-build > "$tmp/c1.log" 2>&1; then
        hc=$(for f in $od; do sha256sum "$f"; done | sha256sum | cut -c1-16)
        oc=$(make -s --no-print-directory glon-outputs CONFIG=$C CONFIG_NO_HOST_CHECKS=1 2>/dev/null)
        extra=; badx=; for f in $oc; do case " $od " in *" $f "*) ;; *) extra="$extra $f"
            src=$(sed -n 's/^PATH=//p' "config/libraries/$(basename "$f" .glon).library"); cmp -s "$f" "$src" || badx="$badx $f" ;; esac; done
        [ "$hd" = "$hc" ] && [ -z "$badx" ] && ok "direct and CONFIG builds: glon $gd, glon + core libraries $hd identical; staged as well:$extra" \
          || bad "parity: direct $gd/$hd, config $(sha256sum glon | cut -c1-16)/$hc; wrong staged:$badx"
        grep -q '^RESULT=ok' "$tmp/c1.log" && ok "config-check: $(grep '^BUDGET' "$tmp/c1.log" | tail -1)" || bad "config-check: $(grep -E '^(BUDGET|RESULT|ERROR)' "$tmp/c1.log" | tr '\n' ' ')"
        m=$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c1.log" | tail -1); cp "$m" "$tmp/m1.glon"
        touch glon.c
        make --no-print-directory CONFIG=$C CONFIG_NO_HOST_CHECKS=1 config-build > "$tmp/c2.log" 2>&1 \
          && cmp -s "$tmp/m1.glon" "$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c2.log" | tail -1)" \
          && ok "a second CONFIG build gives an identical manifest ($(grep -c '^    output:' "$tmp/m1.glon") outputs; record: $(sed -n 's/^    record: "\(.*\)"/\1/p' "$tmp/m1.glon"))" \
          || bad "manifest not reproducible: $(diff "$tmp/m1.glon" "$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c2.log" | tail -1)" | head -4 | tr '\n' ' ')"
        grep -q '^    profile: "general"$' "$tmp/m1.glon" && ok "the manifest records profile general" || bad "manifest profile"
    else bad "CONFIG build failed: $(tail -5 "$tmp/c1.log" | tr '\n' ' ')"; fi
else bad "direct build failed: $(tail -5 "$tmp/direct.log" | tr '\n' ' ')"; fi

echo "== 9 the default build"
[ "$(make -s --no-print-directory glon-outputs)" = "glon glon-lib/binding.glon glon-lib/prelude.glon glon-lib/strings-ext.glon glon-lib/strings.glon" ] \
  && grep -q '^MEM_PROFILE ?= constrained$' Makefile && ok "make glon: the default profile is still constrained and its outputs are unchanged" || bad "default outputs or profile changed"
make --no-print-directory glon MODULES= > /dev/null 2>&1   # leave the default build in place

echo "GLON_CONFIG_GENERAL $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
