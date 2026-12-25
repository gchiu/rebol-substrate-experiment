#!/bin/sh
# evaluators.sh OUT -- Glon's evaluator as native code, for the default build and every profile:
# OUT/default.h, OUT/PROFILE.h.  For S1_AOT_BLOCKS=OUT cc-aot, which takes the one that fits.
set -eu
cd "$(dirname "$0")/../.."; H=$PWD/experiments/s1-aot; mkdir -p "$1/work"; OUT=$(cd "$1" && pwd)
RT="r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"
one() {
    p=$1; s1=s1.c; pf=
    if [ $p != default ]; then
        d=$OUT/work/$p; sh scripts/glon-profile.sh profiles/$p.profile $d > /dev/null; s1=$d/s1_profile.c; pf="-include $d/glon_profile.h"
    fi
    S1_AOT_DUMP=1 $H/cc-aot -std=gnu17 -fwrapv -O1 -w -I. $pf $H/evaluator.c $RT $s1 -o "$OUT/work/$p.x"
    S1_DUMP=$OUT/work/$p.txt "$OUT/work/$p.x"
    echo "$p: $(python3 $H/translate.py "$OUT/$p.h" --evaluator "$OUT/work/$p.txt")"
}
pids=; for p in default $(basename -s .profile profiles/*.profile); do one $p & pids="$pids $!"; done
for i in $pids; do wait $i; done
