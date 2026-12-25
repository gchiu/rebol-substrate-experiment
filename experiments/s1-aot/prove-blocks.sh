#!/bin/sh
# prove-blocks.sh WORK [HEADER...] -- Lean checks the proofs in lean/BlocksProof.lean (a block), lean/Inside.lean (it
# keeps inside M) and lean/RuntimeProof.lean (which block may run, and a whole run) against the pinned
# model, says what they rest on, and compares each HEADER made by translate.py with the one Lean makes from
# its cells, all of it.  WORK is a directory made by lean-setup.sh.
set -eu
B=$(cd "$(dirname "$0")" && pwd); H=$B/lean; W=$(cd "$1" && pwd); shift
L=$W/research/formal-verification/lean; mkdir -p "$W/blocks"
pin() { awk -v k="$1" '$1 == k { print $NF }' "$B/MODEL-PIN"; }
[ "$(git hash-object --no-filters "$L/S1/Model.lean")" = "$(pin model)" ] || { echo "$L/S1/Model.lean is not the pinned model"; exit 1; }
[ "$(cat "$L/lean-toolchain")" = "$(pin toolchain)" ] || { echo "not the pinned toolchain"; exit 1; }
( cd "$L" && lake build S1.Model > /dev/null )
export LEAN_PATH="$W/blocks:$L/.lake/build/lib/lean"
run() { ( cd "$L" && lean "$@" ); }                       # there for lean-toolchain
FILES="Wrap Blocks BlocksProof Inside Runtime RuntimeProof Header"        # each may need those before it
from=$( { run --version; pin model; for f in $FILES; do cat "$H/$f.lean"; done; } | sha256sum)
if [ "$from" != "$(cat "$W/blocks/made-from" 2>/dev/null)" ]; then
    rm -f "$W/blocks/"*.olean "$W/blocks/"*.txt "$W/blocks/made-from"
    for f in $FILES; do
        run -R "$H" -o "$W/blocks/$f.olean" "$H/$f.lean" > "$W/blocks/$f.txt" || { cat "$W/blocks/$f.txt"; exit 1; }
    done
    echo "$from" > "$W/blocks/made-from"
fi
said=$(cat "$W/blocks/BlocksProof.txt" "$W/blocks/Inside.txt" "$W/blocks/RuntimeProof.txt"); echo "$said"
rests="depends on axioms: [propext, Classical.choice, Quot.sound]"
[ "$said" = "'Aot.block_correct' $rests
'Aot.block_inside' $rests
'Aot.s1_run_correct' $rests
'Aot.s1_run_complete' $rests" ] || { echo "not the proofs expected"; exit 1; }
[ $# = 0 ] && exit
for f; do set -- "$@" "$(cd "$(dirname "$f")" && pwd)/$(basename "$f")"; shift; done
run --run "$H/CheckBlocks.lean" "$@"
