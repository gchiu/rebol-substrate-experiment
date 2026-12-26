#!/bin/sh
# prove.sh WORK -- Lean checks Templates.lean, Flow.lean, Cells.lean, Fib.lean, Compose.lean and Modules.lean, says what the proofs rest on, and the proved code is
# compared with what the compiler and support.glon have.  With GLON, a program that runs Glon, the evaluator's rules are compared with it too, and modules.glon with its model.  WORK is a directory made by ../../s1-aot/lean-setup.sh.
set -eu
H=$(cd "$(dirname "$0")" && pwd); A=$H/../../s1-aot; W=$(cd "$1" && pwd)
sh "$A/prove-blocks.sh" "$W" > /dev/null                       # the pinned model, and the arithmetic of S1
L=$W/research/formal-verification/lean; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export LEAN_PATH="$W/blocks:$L/.lake/build/lib/lean:$T"
cd "$L"                                                        # there for lean-toolchain
for f in Templates Flow Cells Fib Compose Modules; do lean -R "$H" -o "$T/$f.olean" "$H/$f.lean" > "$T/said" || { cat "$T/said"; exit 1; }; cat "$T/said" >> "$T/all"; done
cat "$T/all"
# nothing but the axioms of Lean itself, and no proof left out: that would say sorryAx
[ "$(grep -cE "^'Glon\.[A-Za-z0-9_.]+' (does not depend on any axioms|depends on axioms: \[(propext|Classical\.choice|Quot\.sound)(, (Classical\.choice|Quot\.sound))*\])$" "$T/all")" = 53 ] \
    && [ "$(wc -l < "$T/all")" = 53 ] || { echo "not the proofs expected"; exit 1; }
lean --run "$H/ShowTemplates.lean" > "$T/text"
python3 "$H/check-templates.py" < "$T/text"
python3 "$H/check-compose.py" lean "${N:-1000}" 1 ${GLON:+"$GLON" "$T/rules"}
[ -z "${GLON:-}" ] || python3 "$H/check-modules.py" "$GLON" "${N:-1000}" 1
