#!/bin/sh
# collected.sh GLON -- shows a bug of this branch: memory is overwritten after a compiled function gets a new meaning.  GLON: OUT/run/glon of build.sh.
# Prints what the evaluator and the compiled program answer.  They should be the same.
set -e
G=$1; H=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d); trap 'rm -r "$W"' EXIT
cat > "$W/src.glon" <<'X'
[
area: func [ w h ] [ * w h ]
sum: func [ n ] [ either < n 1 [ 0 ] [ + area n n sum - n 1 ] ]
]
X
ONES=$(for i in 1 2 3 4 5 6; do printf '1 1 1 1 1 1 1 1 1 1 '; done)
echo "[ area: func [ w h ] [ + w h ] none ]" > "$W/new.glon"                                              # a compiled function gets a new meaning
echo "[ n: 40000 loop/while [ > n 0 ] [ n: - n 1 reduce [ $ONES] ] none ]" > "$W/garbage.glon"             # its old one is collected
echo "[ n: 3000 all: none loop/while [ > n 0 ] [ n: - n 1 all: reduce [ all 7 7 7 7 ] ] none ]" > "$W/fill.glon"      # and its place used again
echo "[ sum 5 ]" > "$W/call.glon"
echo "[ n: all bad: 0 loop/while [ either = n none [ 0 ] [ 1 ] ] [ bad: + bad either = 7 block-at n 1 [ either = 7 block-at n 4 [ 0 ] [ 1 ] ] [ 1 ]  n: block-at n 0 ] bad ]" > "$W/look.glon"
echo "[ keep-area: :area none ]" > "$W/keep.glon"
python3 "$H/reference.py" "$W/src.glon" "$W/masm.glon" > /dev/null
last() { "$G" "$@" 2>&1 | tail -n 1; }
C="$W/src.glon $H/support.glon $H/link.glon $W/masm.glon"; T="$W/new.glon $W/garbage.glon $W/fill.glon $W/call.glon $W/look.glon"
echo "blocks damaged, evaluated:                              $(last "$W/src.glon" $T)"
echo "blocks damaged, compiled:                               $("$G" $C $T > "$W/out" 2> "$W/err" && tail -n 1 "$W/out" || { echo "the machine stops:"; head -n 3 "$W/err"; })"
echo "the same, with the old function kept under a new name:  $(last $C "$W/keep.glon" $T)"
