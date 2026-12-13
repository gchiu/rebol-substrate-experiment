#!/bin/sh
# GLON-BUFFER-01 benchmark.  Usage: bench.sh <glon> [label]
# Times whole-process runs (startup included; the 'startup' row is the
# baseline) and reports peak RSS.  Uses glon-lib beside the binary.
set -u
G=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); LBL=${2:-}
L="$(dirname "$G")/glon-lib"; LIBS="$L/strings-ext.glon $L/loop.glon $L/bin.glon $L/buf.glon $L/buf-hex.glon"
W=$(mktemp -d "${TMPDIR:-/tmp}/glon-bufbench.XXXXXX")
t() { printf '[ %s ]\n' "$2" > "$W/p.glon"
      /usr/bin/time -f "$LBL $1: %e s %M KB" "$G" $LIBS "$W/p.glon" 2>&1 >/dev/null | tail -1; }
t "startup" "x: 0"
for n in 1024 16384 65536; do
  t "bin/hex $n" "x: bin/hex bin/zeros $n"
  t "buf/hex $n" "x: buf/hex bin/zeros $n"
  t "bin/unhex $n" "h: buf/hex bin/zeros $n x: bin/unhex h"
  t "buf/unhex $n" "h: buf/hex bin/zeros $n x: buf/unhex h"
done
# building 64 KiB from 4-byte fields (a protocol encoder's shape)
t "build 64KiB: buf/append u32 x16384" "b: buf/make 65536 i: 0 loop/repeat 16384 [ buf/append b bin/u32be i i: + i 1 ] x: buf/freeze b"
t "build 64KiB: buf/byte x65536" "b: buf/make 65536 loop/repeat 65536 [ buf/byte b 7 ] x: buf/freeze b"
t "build 64KiB: bin builder 32 x 2KiB" "b: bin/builder c: bin/zeros 2048 loop/repeat 32 [ bin/add b c ] x: bin/bytes b"
t "build 16KiB: s/+ u32 x4096 (quadratic)" "x: \"\" i: 0 loop/repeat 4096 [ x: s/+ x bin/u32be i i: + i 1 ]"
t "build 16KiB: buf/append u32 x4096" "b: buf/make 16384 i: 0 loop/repeat 4096 [ buf/append b bin/u32be i i: + i 1 ] x: buf/freeze b"
# GLON-BUFFER-02 protocol words
t "build 64KiB: buf/u32be x16384" "b: buf/make 65536 i: 0 loop/repeat 16384 [ buf/u32be b i i: + i 1 ] x: buf/freeze b"
t "build 16KiB: buf/u32be x4096" "b: buf/make 16384 i: 0 loop/repeat 4096 [ buf/u32be b i i: + i 1 ] x: buf/freeze b"
t "xdr 1000 fields: u32be+append+pad 4" "b: buf/make 16384 loop/repeat 1000 [ buf/u32be b 3 buf/append b \"abc\" buf/pad b 4 ] x: buf/freeze b"
t "reserve+patch-u32be x1000" "b: buf/make 16 loop/repeat 1000 [ buf/reset b buf/skip b 4 buf/append b \"payload\" buf/patch-u32be b 0 7 ] x: buf/freeze b"
