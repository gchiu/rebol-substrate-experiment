#!/bin/sh
# prove-blocks.sh WORK [HEADER...] -- Lean checks the proofs in lean/BlocksProof.lean (a block) and
# lean/RuntimeProof.lean (which block may run, and a whole run) against the pinned model, says what they
# rest on, and compares each HEADER made by translate.py with the proved translation, text by text.
# WORK is a directory made by lean-setup.sh.
set -eu
H=$(cd "$(dirname "$0")" && pwd)/lean; W=$(cd "$1" && pwd); shift
L=$W/research/formal-verification/lean; mkdir -p "$W/blocks"
( cd "$L" && lake build S1.Model > /dev/null )
export LEAN_PATH="$W/blocks:$L/.lake/build/lib/lean"
run() { ( cd "$L" && lean "$@" ); }                       # there for lean-toolchain
last=
for f in Wrap Blocks BlocksProof Runtime RuntimeProof Header; do        # each needs those before it
    [ "$W/blocks/$f.olean" -nt "$H/$f.lean" ] && [ -e "$W/blocks/$f.txt" ] && { [ -z "$last" ] || [ ! "$W/blocks/$last.olean" -nt "$W/blocks/$f.olean" ]; } ||
        run -R "$H" -o "$W/blocks/$f.olean" "$H/$f.lean" > "$W/blocks/$f.txt" || { cat "$W/blocks/$f.txt"; rm -f "$W/blocks/$f.olean"; exit 1; }
    last=$f
done
said=$(cat "$W/blocks/BlocksProof.txt" "$W/blocks/RuntimeProof.txt"); echo "$said"
rests="depends on axioms: [propext, Classical.choice, Quot.sound]"
[ "$said" = "'Aot.block_correct' $rests
'Aot.s1_run_correct' $rests
'Aot.s1_run_complete' $rests" ] || { echo "not the proofs expected"; exit 1; }
[ $# = 0 ] && exit
for f; do set -- "$@" "$(cd "$(dirname "$f")" && pwd)/$(basename "$f")"; shift; done
run --run "$H/CheckBlocks.lean" "$@"
