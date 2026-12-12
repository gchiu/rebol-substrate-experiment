# GLON-BIN-01 acceptance — binary codec

`part1.glon`, `part2.glon`, `part3.glon` are bounded vector files (the source
parser refuses an over-large single block, so the corpus is split).  They run
after `strings-ext`, `loop` and `bin`:

```sh
make bin-test
# or
./glon glon-lib/strings-ext.glon glon-lib/loop.glon glon-lib/bin.glon \
    tests/bin-g1/part1.glon tests/bin-g1/part2.glon tests/bin-g1/part3.glon
```

66 checks cover BE/LE integers, signed values, lossless 64-bit halves and
decimal text, length prefixes, XDR padding, alignment, a bounds-checked
parser, a bounded builder, and hex round trips with embedded NUL/0xFF.
The target uses `MEM_PROFILE=general`; the constrained profile is not a target.
