#!/bin/sh
# room-lost.sh GLON -- shows a fault of this branch: after an error in the middle of a compiled call, the code space of modules is never given back.
# GLON: OUT/run/glon of build.sh.  Prints how many of 40 replacements of a module go well, without such an error and after one; it should be 40 each time.
set -e
G=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); H=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d); trap 'rm -r "$W"' EXIT
# outside: is an ordinary function in a block, so compiled code is left when it is found there.  The error goes past the call that waits
cat > "$W/src.glon" <<'X'
[
outside: func [ a ] [ raise create-sin 'test 'planned a ]
from: reduce [ :outside ]
area: func [ w h ] [ * w h ]
odd: func [ i ] [ + 1 deep 3 i ]
deep: func [ n i ] [ either = n 0 [ x: block-at from i + x 9 4 ] [ + n deep - n 1 i ] ]
]
X
python3 "$H/reference.py" "$W/src.glon" "$W/masm.glon" --partial > /dev/null
python3 "$H/modules/image.py" "$G" "$W/masm.glon" "$W/module.glon" > /dev/null
echo "[ judge [ odd 0 none ] none ]" > "$W/error.glon"
echo "[ set 'g2m/leaving 0 none ]" > "$W/reset.glon"
echo "[ print + 7000 area 2 3 ]" > "$W/ask.glon"
again=""; i=0; while [ $i -lt 40 ]; do again="$again $W/src.glon $W/module.glon $W/ask.glon"; i=$((i + 1)); done
C="$H/support.glon $H/link.glon $H/modules/modules.glon $W/src.glon $W/module.glon"
said() { "$G" "$@" > "$W/out" 2> "$W/err" || true; echo "$(grep -c '^7006$' "$W/out" || true)   $(grep -o 'SIN!.*' "$W/err" || true)"; }
echo "replacements that go well, no error:                       $(said $C $again)"
echo "after one error in the middle of a compiled call:          $(said $C "$W/error.glon" $again)"
echo "the same, with g2m/leaving set to 0 when no call waits:    $(said $C "$W/error.glon" "$W/reset.glon" $again)"
