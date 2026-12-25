#!/bin/sh
# prove-blocks.sh WORK [HEADER...] -- Lean checks the proof in lean/BlocksProof.lean against the pinned
# model, says what it rests on, and compares each HEADER made by translate.py with the proved
# translation, text by text.  WORK is a directory made by lean-setup.sh.
set -eu
H=$(cd "$(dirname "$0")" && pwd)/lean; W=$(cd "$1" && pwd); shift
L=$W/research/formal-verification/lean; mkdir -p "$W/blocks"
( cd "$L" && lake build S1.Model > /dev/null )
export LEAN_PATH="$W/blocks:$L/.lake/build/lib/lean"
run() { ( cd "$L" && lean "$@" ); }                       # there for lean-toolchain
for f in Wrap Blocks BlocksProof; do
    [ "$W/blocks/$f.olean" -nt "$H/$f.lean" ] && [ "$W/blocks/$f.olean" -nt "$H/Blocks.lean" ] && [ -e "$W/blocks/$f.txt" ] ||
        run -R "$H" -o "$W/blocks/$f.olean" "$H/$f.lean" > "$W/blocks/$f.txt" || { cat "$W/blocks/$f.txt"; rm -f "$W/blocks/$f.olean"; exit 1; }
done
said=$(cat "$W/blocks/BlocksProof.txt"); echo "$said"
[ "$said" = "'Aot.block_correct' depends on axioms: [propext, Classical.choice, Quot.sound]" ] || { echo "not the proof expected"; exit 1; }
[ $# = 0 ] && exit
for f; do set -- "$@" "$(cd "$(dirname "$f")" && pwd)/$(basename "$f")"; shift; done
run --run "$H/CheckBlocks.lean" "$@"
