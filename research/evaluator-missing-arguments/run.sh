#!/bin/sh
# run.sh GLON -- each call of the examples alone, judged: what GLON makes of an argument that is not there
H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp); trap 'rm -f "$T"' EXIT; bad=0
while read -r call; do
    echo "[ e: judge [ $call ] told e ]" > "$T"; out=$(timeout 20 "$1" "$H/examples.glon" "$T" 2>&1); got=$(printf '%s\n' "$out" | tail -1)
    case $out in *halted*) got="stops the machine" ;; esac
    [ "$got" = missing-argument ] && ok=right || { ok=WRONG; bad=1; }
    printf '%-14s %-24s %s\n' "$call" "$got" "$ok"
done <<'X'
h 1
h 1 2
one
one one
+ 1
+ 1 one
x:
do
either 1 [ 5 ]
k 3
r 3
X
exit $bad
