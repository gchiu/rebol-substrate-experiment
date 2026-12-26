#!/bin/sh
# evaluators.sh OUT -- Glon's evaluator as native code, for the default build and every profile:
# OUT/default.h, OUT/PROFILE.h.  For S1_AOT_BLOCKS=OUT cc-aot, which takes the one that fits.
# Needs a C compiler and sh.  The translator is the one in Glon, run by $GLON (translator.sh).
# Exits 0 only if every one of these files was made, now, and is whole.
set -eu
[ $# = 1 ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
cd "$(dirname "$0")/../.."; R=$PWD; H=$R/experiments/s1-aot; mkdir -p "$1/work"; OUT=$(cd "$1" && pwd); CC1=${HOSTCC:-cc}
RT="r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"; . "$H/translator.sh"
one() {
    p=$1; s1=s1.c; pf=
    if [ $p != default ]; then
        d=$OUT/work/$p; sh scripts/glon-profile.sh profiles/$p.profile $d > /dev/null || return 1; s1=$d/s1_profile.c; pf="-include $d/glon_profile.h"
    fi
    S1_AOT_CC=$CC1 S1_AOT_DUMP=1 "$H/cc-aot" -std=gnu17 -fwrapv -O1 -w -I. $pf $H/evaluator.c $RT $s1 -o "$OUT/work/$p.x" || return 1
    S1_DUMP=$OUT/work/$p.txt "$OUT/work/$p.x" && [ -s "$OUT/work/$p.txt" ] || return 1
    said=$(translate "$OUT/$p.h" --evaluator "$OUT/work/$p.txt") || return 1
    echo "$p: $said"
}
all="default $(cd profiles && ls *.profile | sed 's/\.profile$//')"; pids=; bad=0
for p in $all; do rm -f "$OUT/$p.h" "$OUT/work/$p.txt" "$OUT/work/$p.x"; done
need_translator "$OUT/work"
for p in $all; do one $p & pids="$pids $!"; done
for i in $pids; do wait $i || bad=1; done
for p in $all; do named "$OUT/$p.h" || { echo "$p: there is no $OUT/$p.h" >&2; bad=1; }; done
exit $bad
