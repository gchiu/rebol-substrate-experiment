# GLON-BINARY-DIALECT-01 — reusable binary codec

Status: implemented in ordinary Glon as `modules/bin.glon`; tested by
`make bin-test` (**66 checks**). No C code, no Firebird protocol, no frozen S1
change. Part of the TCP-03 acceptance line.

## 1. REBOL precedent

REBOL treats binary data as a first-class series:

- **`binary!`** is a series of bytes. Literals are base-16 by default
  (`#{DEADBEEF}`), with base-2 (`2#{...}`) and base-64 (`64#{...}`) forms.
- **`to-binary`** converts values to bytes. Integers use network order, which
  REBOL defines as big-endian: `to-binary 1` is
  `#{0000000000000001}`; `to-binary [1 1]` emits one byte per block integer.
  `to-integer` reads a binary back as a big-endian integer.
- **`enbase`/`debase`** convert between binary and textual bases 2, 16, 64
  (and 36/85), e.g. `enbase #{12abcd45} 16` → `"12ABCD45"` and
  `debase "MTIzNA==" 64` → `#{31323334}`. `debase` raises `invalid-data` on a
  malformed length; R3 differs from R2, which returned `none`.
- **`to-hex`** returns an `issue!` hex form, and `to-integer #7B` reads it
  back; `dehex` decodes URL `%xx` escapes.
- **Series operations** provide the manipulation idioms: `pick`, `poke`,
  `copy/part`, `append`, `insert`, `change`, `clear`, `find`, `skip`, `at`,
  `length?`, plus `parse` over a binary series with `#{...}` literals and
  `skip`/`to`/`thru`/`copy` rules.
- **Ports** are read as binary streams: `open/direct/binary/no-wait` and
  `copy port`/`read/part`; REBOL 2's `read-io`/`write-io` take explicit byte
  buffers. Protocol drivers (DocKimbel's MySQL, Oldes' Postgres) read a length
  prefix, `copy/part` the packet, decode fields in place, and use `parse` for
  textual protocol sections.

Glon has no `binary!` datatype and no mutable byte series. `STRING!` is an
immutable byte sequence with one byte per managed cell, `s/+` concatenates,
`s/at`/`s/span` read, and `mk-string [bytes...]` constructs. `bin.glon` keeps
the REBOL mental model while respecting those semantics: the codec returns
and consumes `STRING!` bytes, including embedded NULs.

## 2. API

Loaded after `strings-ext` and `loop`:

```sh
./glon glon-lib/strings-ext.glon glon-lib/loop.glon glon-lib/bin.glon app.glon
```

All indices are 0-based; all multi-byte integers are explicitly BE or LE.

### Integers

```
bin/u8 n                 bin/i8 n
bin/u16be n  u16le n     bin/i16be n  i16le n
bin/u32be n  u32le n     bin/i32be n  i32le n
bin/u64be hi lo  u64le hi lo
bin/i64be hi lo  i64le hi lo
bin/get-u8 s i
bin/get-u16be s i   get-u16le s i   get-i16be/le
bin/get-u32be s i   get-u32le s i   get-i32be/le
bin/get-u64be s i   get-u64le s i      -> [hi lo]
```

`u32` values fit the native integer, so `u32be 4294967295` is exact. `i32`
accepts a signed native integer and writes two's complement.

### Lossless 64-bit values

A 64-bit value is always **two unsigned 32-bit halves** `[hi lo]`, never one
native integer. This is exact on native builds. Each half is a `u32`, so
the WASM profile's ±2^27 integer range cannot represent the constants; the
codec is native-only (the constrained 64K profile is likewise not a target).

```
bin/u64-text hi lo          exact decimal text, 0 .. 18446744073709551615
bin/i64-text hi lo          signed decimal text, -9223372036854775808 ..
bin/u64-from-text s         -> [hi lo], raises 'range on overflow
bin/i64-from-text s         -> [hi lo], two's complement, accepts "-";
                            raises 'range outside i64
```

The arithmetic uses at most `9 * 2^32 + 2^32` per step, safely below the native
range. `i64` negative magnitude is computed by two's-complement inversion;
`-0` normalises to `[0 0]`; an overflow re-encode comparison rejects inputs
above `2^64-1`.

### Slices, padding, alignment

```
bin/slice s i n            strict; SIN! 'bin 'short on a bad span
bin/pad-right s n          zero pad, raise if longer
bin/pad-left s n
bin/align s n              zero pad to a multiple of n
bin/zeros n
```

### Length-prefixed and XDR fields

```
bin/lp8 s                  one-byte length + bytes
bin/lp16be s  lp16le s
bin/lp32be s  lp32le s
bin/xdr s                  u32be length + bytes + zero pad to 4

bin/get-lp8 s i  -> [bytes next]
bin/get-lp16be/le, get-lp32be/le
bin/get-xdr s i  -> [bytes next]   checks the padding is zero
```

### Parser and builder

A parser is a three-cell block `[bytes offset limit]`; it is advanced in place
with the checked `bin/block-set!` (a local masm store into a managed block):

```
bin/parser s
bin/p-offset p   bin/p-left p   bin/p-skip p n
bin/p-bytes p n  bin/p-u8/u16be/u16le/u32be/u32le/u64be/u64le p
bin/p-lp8 p      bin/p-lp32be p   bin/p-xdr p
```

Every read is bounds checked and raises `SIN! 'bin 'short` with
`[offset length available]`. `get-xdr` rejects non-zero padding with
`SIN! 'bin 'xdr 'padding`.

The builder holds at most **32 chunks and 65,536 bytes**. It is one managed
block `[total count chunk...]`, so construction is bounded and never grows an
unbounded queue:

```
b: bin/builder
bin/add b bin/u16be 1
bin/add b bin/xdr "abc"
bin/length b
bin/bytes b        concatenates at most 32 chunks
bin/reset b
```

Exceeding a chunk or byte limit raises `SIN! 'bin 'limit`.

### Hex

`bin/hex s` and `bin/unhex h` handle arbitrary bytes, including NUL and 0xFF;
`unhex` accepts upper/lower case and rejects an odd length or bad digit.

## 3. Decisions

| # | Decision | Reason |
|---|---|---|
| B1 | Bytes are `STRING!`, no new datatype | Glon strings already carry arbitrary bytes; no host change |
| B2 | Explicit BE/LE in every name | avoids REBOL's implicit network order surprise |
| B3 | 64-bit values are `[hi lo]` | lossless on every profile, unlike one native integer |
| B4 | Decimal text helpers are exact | SQL/Firebird values and diagnostics need no float |
| B5 | Parser and builder are bounded | no unbounded allocation from untrusted input |
| B6 | XDR is a first-class helper | Firebird/ONC RPC and the SQL wire use 4-byte XDR |
| B7 | Pure Glon | no C protocol code; reusable by any backend |

## 4. Tests

`make bin-test` builds `MODULES=loop MEM_PROFILE=general` and runs three
bounded vector files (`part1..3`) under `glon-lib/bin.glon`. 66 checks cover:

- BE/LE u16/u32/u64 and signed i8/i16/i32;
- decode round trips including high halves and negatives;
- 64-bit decimal: 0, 2^32-1, 2^32, 2^64-1, -1, -2^32, i64-min, from-text
  max/min/overflow;
- lp8/lp16/lp32 both endians, XDR with 0/1/3 byte padding, zero-padding check;
- pad-left/right/align, fixed-width rejection;
- parser sequential fields, offsets, short-read `SIN!`, XDR padding error;
- builder byte and chunk limits;
- hex round trip with embedded NUL and 0xFF, odd-length rejection.

## 5. SQL / Firebird coordination

`GLON-BINARY-DIALECT-01-SQL-COORDINATION.md` records the questions for the
SQL dialect owner: value tags, 64-bit representation (`[hi lo]` or decimal
text), decimal/NUMERIC, timestamps, blobs, NULL, and parameter binding. TCP
stays byte-transparent; Firebird protocol work waits for agreement.

## 6. Limits

- The builder is intentionally small (32 chunks/64 KiB); a larger packet is
  streamed in pieces.
- `bin/bytes` concatenates chunks left to right; 32 chunks is bounded but not
  a general rope.
- No compression, encryption, floating point or decimal arithmetic.
- The module needs `loop` and `strings-ext`; it is not auto-loaded by the CLI.
- `make bin-test` uses the `general` profile; the constrained 64K profile is
  not a target for the test corpus.
