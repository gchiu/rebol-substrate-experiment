#!/bin/sh
# Re-check the S1 proofs three ways, then show that the checkers reject a planted false theorem.
# Terms (CHECKING-TERMS.md): leanchecker is an official kernel replay (same kernel code; not
# independent); lean4lean is a second kernel implementation (partial independence). Neither is
# genuinely independent proof checking.
# Usage: checkers/run_checkers.sh LEAN4LEAN_BINARY
# Needs Lean 4.33.1 on PATH. Run from any directory.
set -u
L4L=$1
HERE=$(cd "$(dirname "$0")" && pwd)
LEAN=$HERE/../lean
cd "$LEAN"
echo "== 1. lake build (elaboration + C++ kernel)"; lake build 2>&1 | tail -1; lake build S1.All 2>&1 | tail -1
echo "== 2. axiom audit"; LEAN_PATH=.lake/build/lib/lean lean Audit.lean | sed 's/.*depends on axioms: //' | sort | uniq -c
echo "== 3. leanchecker --fresh S1.All (replay through the C++ kernel, imports included)"
lake env leanchecker --fresh S1.All; echo "   exit $?"
echo "== 4. lean4lean S1 (second kernel; imports assumed)"
lake env "$L4L" S1; echo "   exit $?"
echo "== 5. lean4lean --fresh S1.All (second kernel; every import re-checked)"
lake env "$L4L" --fresh S1.All; echo "   exit $?"
echo "== 6. negative control: a false theorem built without the kernel check"
cd "$HERE/negative-control"
lake build NegCtl NegCtlOk 2>&1 | tail -1
for m in NegCtl NegCtlOk; do
  lake env leanchecker "$m" > /dev/null 2>&1; a=$?
  lake env "$L4L" "$m" > /dev/null 2>&1; b=$?
  echo "   $m: leanchecker exit $a, lean4lean exit $b"
done
echo "   expected: NegCtl rejected by both (non-zero), NegCtlOk accepted by both (0)"
