#!/bin/sh
# closed-twice.sh GLON -- shows a bug of this branch: memory is overwritten after a module is taken out, or replaced, in the middle of one of its own calls.
# GLON: OUT/run/glon of build.sh.  Prints how many of 800 new functions are damaged; it should be 0.
set -e
G=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); H=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d); trap 'rm -r "$W"' EXIT
# outside: is an ordinary function in a block, so compiled code is left when it is found there.  It takes the module out
cat > "$W/src.glon" <<'X'
[
outside: func [ a ] [ g2m/unload 'area + a 100 ]
from: reduce [ :outside ]
area: func [ w h ] [ * w h ]
odd: func [ i ] [ + 1 deep 3 i ]
deep: func [ n i ] [ either = n 0 [ x: block-at from i + x 9 4 ] [ + n deep - n 1 i ] ]
]
X
echo "[ odd 0 ]" > "$W/call.glon"
echo "[ gc: masm 0 [ CALL collect ARITY 0 EXIT ] area: 0 odd: 0 deep: 0 gc none ]" > "$W/garbage.glon"      # its functions are collected
echo "[ kept: none n: 800 loop/while [ > n 0 ] [ n: - n 1 kept: reduce [ kept func [ q ] [ q ] ] ] none ]" > "$W/fill.glon"      # and their place used again
echo "[ g2m/sweep none ]" > "$W/sweep.glon"                                                                              # loading any module does this too
echo "[ j: kept bad: 0 loop/while [ either = j none [ 0 ] [ 1 ] ] [ f: block-at j 1 bad: + bad either = 7 f 7 [ 0 ] [ 1 ]  j: block-at j 0 ] bad ]" > "$W/look.glon"
python3 "$H/reference.py" "$W/src.glon" "$W/masm.glon" --partial > /dev/null
python3 "$H/modules/image.py" "$G" "$W/masm.glon" "$W/module.glon" > /dev/null
C="$H/support.glon $H/link.glon $H/modules/modules.glon $W/src.glon $W/module.glon $W/call.glon"; T="$W/garbage.glon $W/fill.glon $W/sweep.glon $W/look.glon"
said() { "$G" "$@" > "$W/out" 2> "$W/err" && tail -n 1 "$W/out" || { echo "the machine stops:"; head -n 3 "$W/err"; }; }
echo "functions damaged:                                    $(said $C $T)"
echo "the same, with g2m/sweep directly after the call:   $(said $C "$W/sweep.glon" $T)"
