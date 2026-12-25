#!/bin/sh
# build_apps.sh OUT [CC [SUFFIX [FLAGS]]] -- the programs bench_apps.py times, each with
# frozen S1 (OUT/frozen) and with the fast backend (OUT/fast), otherwise the same.
set -eu
cd "$(dirname "$0")/../.."
OUT=$1; CC=${2:-cc}; X=${3:-}; F="${4:-} -std=gnu17 -fwrapv -O2 -w -I."
for p in large constrained-notask; do sh scripts/glon-profile.sh profiles/$p.profile build/profile/$p > /dev/null; done
RT="r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"
make -s glon-lib/prelude.glon glon-lib/binding.glon glon-lib/strings.glon glon-lib/strings-ext.glon
mkdir -p "$OUT/frozen" "$OUT/fast"
make_one() {  # NAME PROFILE SOURCES...
    name=$1; profile=$2; shift 2
    if [ $profile = - ]; then s1=$PWD/s1.c; pf=; else
        d=build/profile/$profile; s1=$PWD/$d/s1_profile.c; pf="-include $d/glon_profile.h"; fi
    $CC $F $pf "$@" "$s1" -o "$OUT/frozen/$name$X" &
    $CC $F $pf "$@" "-DS1_FROZEN_SOURCE=\"$s1\"" experiments/s1-fast/s1_fast.c -o "$OUT/fast/$name$X" &
    wait
}
clock="-include experiments/s1-fast/win-clock.h"      # does nothing where there is a clock
make_one fib - $clock r0_s1_p6b_bench.c r0_s1_runtime.c
make_one traffic - $clock r0_s1_traffic_bench.c r0_s1_runtime.c
make_one glon - glon.c $RT
make_one glon-large large glon.c $RT
make_one patrol - demos/patrol/patrol_tests.c r0_s1_g1a.c r0_s1_runtime.c
make_one kaka constrained-notask demos/kaka/kaka_tests.c r0_s1_g1a.c r0_s1_runtime.c
for k in frozen fast; do cp -r glon-lib "$OUT/$k/"; done      # the command line looks for it beside itself
