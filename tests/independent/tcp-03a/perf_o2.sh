#!/bin/sh
# Usage: perf_o2.sh <source tree>  -- builds an -O2 MODULES=loop general glon
# in the tree, then times bin/hex, bin/unhex, the masm prototype and the
# allocator pattern (66-byte strings alone vs interleaved with 1-byte ones).
set -u
S=$1; H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d)
cd "$S" && make -B --no-print-directory glon MODULES=loop MEM_PROFILE=general CFLAGS="-std=c17 -fwrapv -Wall -Wextra -O2 -g" >/dev/null 2>&1 || exit 2
L="glon-lib/strings-ext.glon glon-lib/loop.glon glon-lib/bin.glon $H/raw_hex_prototype.glon"
t() { printf '[ %s ]\n' "$2" > "$W/p.glon"; /usr/bin/time -f "$1: %e s %M KB" ./glon $L "$W/p.glon" 2>&1 >/dev/null | tail -1; }
for n in 1024 16384 65536; do
  t "bin/hex $n" "x: bin/hex bin/zeros $n"
  t "bin/unhex $n" "x: bin/unhex bin/hex bin/zeros $n"
  t "prototype hex $n" "x: proto/hex bin/zeros $n"
done
t "alloc 66-byte x65536" "big: bin/zeros 65536 loop/repeat 65536 [ x: s/raw-slice big 0 66 ]"
t "alloc 66+1-byte x32768" "big: bin/zeros 65536 loop/repeat 32768 [ x: s/raw-slice big 0 66 y: s/raw-slice big 0 1 ]"
t "checked s/at x65536" "big: bin/zeros 64 loop/repeat 65536 [ x: s/at big 5 ]"
t "unchecked s/raw-at x65536" "big: bin/zeros 64 loop/repeat 65536 [ x: s/raw-at big 5 ]"
