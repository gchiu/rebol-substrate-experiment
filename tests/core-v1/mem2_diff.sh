#!/bin/sh
# tests/core-v1/mem2_diff.sh - Issue #5 backport of GLON-MEM-2/3 (make mem2-diff-test).
#
# For each profile: the free-block hint (forced, -DR0S1_ALLOC_HINT) against the
# original scan (-DR0S1_ALLOC_SCAN_FROM_BASE) must print identical heap layouts,
# live counts and collection counts per chunk (first fit and the collector are
# deterministic); the hint build checks its invariant at every chunk.  The
# profile's default build must select the hint only where the code region is
# larger than the 16,384-cell baseline (HINT_PROFILES).  [dump] and allocator
# lines are not compared.
# Usage: sh tests/core-v1/mem2_diff.sh BUILD_DIR PROFILE...
b=$1; shift
HINT_PROFILES=${HINT_PROFILES:-server-https}
status=0
for p in "$@"; do
    for v in hint base default; do "$b/mem2-$p-$v" > "$b/mem2-$p-$v.txt" 2>&1; eval "rc_$v=\$?"; done
    for v in hint base; do grep -v -e '^\[dump\]' -e '^allocator ' "$b/mem2-$p-$v.txt" > "$b/mem2-$p-$v.cmp"; done
    n=$(grep -c layout "$b/mem2-$p-hint.txt")
    if [ "$n" -gt 0 ] && cmp -s "$b/mem2-$p-hint.cmp" "$b/mem2-$p-base.cmp"; then
        echo "  ok: $p: hint vs scan identical ($n heap layouts; exit $rc_hint / $rc_base)"
    else
        echo "  FAIL: $p: hint vs scan DIFFERENT or empty ($n layouts)"; diff "$b/mem2-$p-base.cmp" "$b/mem2-$p-hint.cmp" | head -6; status=1
    fi
    [ "$rc_hint" -eq 0 ] && [ "$rc_base" -eq 0 ] && [ "$rc_default" -eq 0 ] || { echo "  FAIL: $p: nonzero exit"; status=1; }
    grep -q 'MEM2_ALLOC_DIFF DONE (0 invariant failures)' "$b/mem2-$p-hint.txt" || { echo "  FAIL: $p: hint invariant"; status=1; }
    want=scan-from-base; case " $HINT_PROFILES " in *" $p "*) want=free-block-hint;; esac
    got=$(sed -n 's/^allocator //p' "$b/mem2-$p-default.txt")
    if [ "$got" = "$want" ]; then echo "  ok: $p: default build selects $got"; else echo "  FAIL: $p: default selects '$got', expected $want"; status=1; fi
done
[ $status -eq 0 ] && echo "MEM2_DIFF PASS" || echo "MEM2_DIFF FAIL"
exit $status
