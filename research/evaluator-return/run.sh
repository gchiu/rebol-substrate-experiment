#!/bin/sh
# run.sh GLON -- each call of the examples alone, with what it should give and what GLON gives
H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp); trap 'rm -f "$T"' EXIT
while read -r want call; do
    echo "[ $call ]" > "$T"; out=$("$1" "$H/examples.glon" "$T" 2>&1); got=$(printf '%s\n' "$out" | tail -1)
    case $out in *halted*) got="stops the machine" ;; esac
    [ "$got" = "$want" ] && ok="right" || ok="WRONG"
    printf '%-10s should give %-5s gives %-18s %s\n' "$call" "$want" "$got" "$ok"
done <<'X'
3 direct 3
3 by-name 3
3 three 3
3 four 3
3 closure 3
1 even 2
0 even 1
1007 h 1
2014 + h 1 h 1
X
