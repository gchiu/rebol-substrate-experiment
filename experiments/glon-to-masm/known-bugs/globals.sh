#!/bin/sh
# globals.sh GLON -- the globals of globals.glon, evaluated and after its compiled form is loaded.  They should be the same, and are not
set -e
glon=$1; here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
python3 "$here/../reference.py" "$here/globals.glon" "$work/masm.glon"
for name in a b i j k n p s t ok; do
    echo "[ $name ]" > "$work/q.glon"
    evaluated=$("$glon" "$here/globals.glon" "$work/q.glon" | tail -n 1)
    compiled=$("$glon" "$here/globals.glon" "$here/../support.glon" "$here/../link.glon" "$work/masm.glon" "$work/q.glon" | tail -n 1 | tr -cd '[:print:]')
    if [ "$evaluated" = "$compiled" ]; then echo "$name  $evaluated  kept"; else echo "$name  $evaluated  OVERWRITTEN: $compiled"; fi
done
