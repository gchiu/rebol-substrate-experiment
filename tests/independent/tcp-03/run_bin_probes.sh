#!/bin/sh
# Usage: run_bin_probes.sh <glon built with MODULES=loop> <source tree>
# B5 (whole-process halt) and B6 (quadratic hex) are separate because they
# halt the process or take minutes: pass --halt or --hex to run them.
set -u
G=$1; S=$2; H=$(dirname "$0")
L="$S/glon-lib/strings-ext.glon $S/glon-lib/loop.glon $S/glon-lib/bin.glon $H/probe_prelude.glon"
W=$(mktemp -d)
case "${3:-}" in
--halt) printf '[ r: pr/try "zeros 1e8" [ bin/zeros 100000000 ] ]\n' > "$W/p.glon"; "$G" $L "$W/p.glon"; echo "rc=$?";;
--hex)  for n in 4096 16384; do printf '[ s/print s/from-int s/length bin/hex bin/zeros %s ]\n' $n > "$W/p.glon"; /usr/bin/time -f "hex $n bytes: %e s" "$G" $L "$W/p.glon"; done;;
*)      "$G" $L "$H/bin_probes.glon" 2>&1 | grep -v '^#\[func\]';;
esac
