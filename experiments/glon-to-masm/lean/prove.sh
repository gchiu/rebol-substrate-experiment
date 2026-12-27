#!/bin/sh
# prove.sh WORK -- Lean checks Templates.lean, Flow.lean, Cells.lean, Fib.lean, Compose.lean, Modules.lean, Search.lean, Constant.lean and Self.lean, says what the proofs rest on, and the proved code is
# compared with what the compiler and support.glon have.  With GLON, a program that runs Glon, the evaluator's rules are compared with it too, and modules.glon with its model.  WORK is a directory made by ../../s1-aot/lean-setup.sh.
set -eu
H=$(cd "$(dirname "$0")" && pwd); A=$H/../../s1-aot; W=$(cd "$1" && pwd)
sh "$A/prove-blocks.sh" "$W" > /dev/null                       # the pinned model, and the arithmetic of S1
L=$W/research/formal-verification/lean; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export LEAN_PATH="$W/blocks:$L/.lake/build/lib/lean:$T"
cd "$L"                                                        # there for lean-toolchain
for f in Templates Flow Cells Fib Compose Modules Search Constant Self; do lean -R "$H" -o "$T/$f.olean" "$H/$f.lean" > "$T/said" || { cat "$T/said"; exit 1; }; cat "$T/said" >> "$T/all"; done
cat "$T/all"
# nothing but the axioms of Lean itself, and no proof left out: that would say sorryAx
[ "$(grep -cE "^'Glon\.[A-Za-z0-9_.]+' (does not depend on any axioms|depends on axioms: \[(propext|Classical\.choice|Quot\.sound)(, (Classical\.choice|Quot\.sound))*\])$" "$T/all")" = 73 ] \
    && [ "$(wc -l < "$T/all")" = 73 ] || { echo "not the proofs expected"; exit 1; }
lean --run "$H/ShowTemplates.lean" > "$T/text"
python3 "$H/check-templates.py" < "$T/text"
python3 "$H/check-compose.py" lean "${N:-1000}" 1 ${GLON:+"$GLON" "$T/rules"}
[ -z "${GLON:-}" ] || python3 "$H/check-modules.py" "$GLON" "${N:-1000}" 1
# is the search for references that of Search.lean?  WORK2, which ../modules/replace.py has filled, and HEADER, the build's glon_profile.h
[ -z "${GLON:-}" ] || [ -z "${WORK2:-}" ] || python3 "$H/check-search.py" "$GLON" "$WORK2" "$HEADER" 600 1
