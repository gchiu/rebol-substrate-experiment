#!/bin/sh
# lean-setup.sh WORK -- the pinned Lean model of S1 (MODEL-PIN) and ExtRunner.lean, built for lean_diff.py.
# Needs Lean 4.33.1's lake in the PATH; about a minute.
set -eu
H=$(cd "$(dirname "$0")" && pwd); cd "$H/../.."
pin() { awk -v k="$1" '$1 == k { print $NF }' "$H/MODEL-PIN"; }
commit=$(pin commit); blob=$(pin model)
git cat-file -e "$commit" 2>/dev/null || { echo "fetch branch $(pin branch) first"; exit 1; }
[ "$(git rev-parse "$commit:research/formal-verification/lean/S1/Model.lean")" = "$blob" ] || { echo "not the pinned model"; exit 1; }
[ "$(git show "$commit:research/formal-verification/lean/lean-toolchain")" = "$(pin toolchain)" ] || { echo "not the pinned toolchain"; exit 1; }
mkdir -p "$1"; W=$(cd "$1" && pwd)
git archive "$commit" research/formal-verification/lean research/formal-verification/diff | tar x -C "$W"
L=$W/research/formal-verification/lean
(cd "$L" && lake build s1model && cp .lake/build/bin/s1model "$W/model" && cp "$H/ExtRunner.lean" Runner.lean && cp "$H/lean/Wrap.lean" . &&
    printf '\n[[lean_lib]]\nname = "Wrap"\n' >> lakefile.toml && lake build s1model && cp .lake/build/bin/s1model "$W/extended")
