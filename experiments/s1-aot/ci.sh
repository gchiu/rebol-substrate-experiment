#!/bin/sh
# ci.sh proof|tests|changes|apps WORK [RECIPE...] -- what .github/workflows/glon-aot-verify.yml runs; also works by hand.
# Needs Lean in the PATH (lean-install.sh) and the branch with the model.  WORK is a directory for all it makes.
#   proof     the frozen S1; both proofs from their sources, checked a second time by leanchecker; the evaluator of every
#             profile and every recipe's file against the proved translation; that false files and false rules are refused
#   tests     random programs: native code against frozen S1 and the model, the proved rules against s1_aot.c
#   changes   that mistakes in the backend, and translations that no longer fit, are noticed
#   apps      the proved rules against s1_aot.c inside real programs
set -eux
what=$1; mkdir -p "$2"; W=$(cd "$2" && pwd); shift 2
cd "$(dirname "$0")"; H=$PWD
(cd ../.. && bash check-frozen-s1.sh)
proof() { rm -rf "$W/lean"; ./lean-setup.sh "$W/lean"; ./prove-blocks.sh "$W/lean"; }
case $what in
proof)
    proof
    L=$W/lean/research/formal-verification/lean
    (cd "$L" && LEAN_PATH=$W/lean/blocks:$L/.lake/build/lib/lean leanchecker S1.Model Wrap Blocks BlocksProof Inside Runtime RuntimeProof)
    R=$(cd ../.. && pwd); CC1=cc; . ./translator.sh; need_translator "$W"          # the translator in Glon, on frozen S1, once for all
    rm -rf "$W/evaluators"; ./evaluators.sh "$W/evaluators"
    ./prove-blocks.sh "$W/lean" "$W"/evaluators/*.h
    for r in recipes/*.aot; do ./aot.sh build "$r" "$W/$(basename "$r" .aot)" --lean "$W/lean"; done
    ./check-header.py "$W/lean" "$W/evaluators/default.h"
    ./check-rules.py "$W/lean" ;;
tests)
    proof
    ./random_diff.py 911 4000 16 -O1
    CC="cc -m32" ./random_diff.py 914 2000 16 -O1
    ./runtime_diff.py "$W/lean" 1000 400
    CC="cc -m32" ./runtime_diff.py "$W/lean" 4000 200 -O0
    ./runtime_diff.py "$W/lean" 7000 200 -O2 -DS1_FAST_SWITCH
    ./lean_diff.py "$W/lean" 48 300 64 -O2
    ./lean_diff.py "$W/lean" 49 300 32 -O1 ;;
changes)
    ./check-stale.py aot.sh
    ./check-stale.py aot.py
    ./check-mistakes.py ;;
apps)
    proof
    ./runtime_apps.py "$W/lean" "$W/apps" 16 10000 1 "$@" ;;
*) exit 2 ;;
esac
