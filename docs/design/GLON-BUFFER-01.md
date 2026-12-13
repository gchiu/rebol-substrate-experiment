# GLON-BUFFER-01 — bounded byte-buffer builder and whole-string hex codecs

> Superseded in part by `GLON-BUFFER-02.md`: buffers are now opaque owned
> handles, the error contract is `'buf <class> <operation>`, the protocol
> words (u16be/u16le/u32be, skip, pad, patch-u32be, at, reset) were added and
> the codecs moved to `modules/buf-hex.glon`.  This record is kept as the 01
> history.

Status: implemented as the optional library `modules/buf.glon` on branch
`io-hardening/01`; tested by `make buf-test` (84 checks + heap-exhaustion
record).  Pure Glon over masm: **no C change, no host id, no frozen S1
change, no change to `bin.glon`**.  Programs that do not load `buf.glon` pay
nothing (the executable is byte-identical with or without it).

Motivation: the TCP-03A re-acceptance measured `bin/hex` at 13.3 s and
`bin/unhex` at 29.9 s for 64 KiB at `-O2` (all in the evaluator), and found
that building a byte string piece by piece costs a copy per step.

## 1. REBOL precedent

- **Mutable series with a capacity hint.**  REBOL/Core: "Use the make
  function to create a new series from a series datatype and an initial
  size. The size is an estimate of the size needed for the series. If the
  initial size is too small, the series will automatically expand"
  (rebolcore-6, Series).  `append` "works in the same way as insert, but
  always inserts at the tail"; `change` overwrites in place.
- **binary! elements are bytes.**  R3: "a single element of a binary series is
  an integer ranging from 0-255", and an integer inserted or poked into a
  binary "will be taken as-is" (r3/docs/datatypes/binary).
- **Whole-series codecs.**  `enbase/base x 16` and `debase/base s 16` convert
  a whole series in one call; `debase` returns NONE when the input cannot be
  decoded (r3/docs/functions/enbase, debase).
- **Making a series read-only.**  R3 `protect` "protects string!, block!, and
  other series from modification (making them read-only.)", shallow unless
  `/deep` (r3/docs/functions/protect).
- Red's `binary!` has the same model (red/docs datatypes/binary).
- Ren-C `freeze`/`const` semantics were not verified from a primary source and
  are not relied on.

Glon's departure: ordinary strings stay **immutable** (shared freely, as they
are now), so mutation is confined to one explicit object with a lifecycle.
REBOL's sharing hazard ("Multiple variables can refer to the same series";
"Using copy assures that a new series is created") is avoided rather than
documented: a string never changes after anyone can see it.  The buffer is
bounded (no automatic expansion: Glon's heap is non-moving and finite), and a
failed decode is a SIN! rather than NONE.

## 2. Interface

```
b: buf/make 4096         ; capacity in bytes, 1 .. buf/max-bytes (65,536)
buf/append b "bytes"     ; append a STRING!'s bytes; returns b
buf/byte b 255           ; append one byte 0..255; returns b
buf/patch b 0 "abcd"     ; overwrite bytes already written (a length prefix)
buf/length b             ; bytes written
buf/capacity b
s: buf/freeze b          ; the bytes as an immutable STRING!; b is now dead

buf/hex "..."            ; whole-string hex, lower case (= bin/hex output)
buf/unhex "..."          ; whole-string decode, either case (= bin/unhex)
```

`buf/make`, `buf/append`, `buf/byte`, `buf/patch` and `buf/freeze` correspond
to REBOL's `make binary! n`, `append`, `append` of an integer, `change` and
`protect`/`copy`.  `buf/freeze` is the one difference that matters: it ends
the buffer instead of protecting it, so the string it returns is an ordinary
Glon string.

Errors are recoverable SIN! values `'buf …`: `'type` (not a buffer, or wrong
argument type), `'range` (bad byte, offset or capacity), `'limit` (an append
past capacity — nothing is written — or a capacity above `buf/max-bytes`),
`'frozen` (use after freeze), `'hex` (odd length or a non-hex character).

## 3. Semantics

- **Storage.**  `buf/make n` makes one managed-heap allocation with room for
  `n` bytes (one cell per byte, as every Glon string).  Appends write in place;
  building N bytes costs O(N) and no intermediate strings.
- **Ownership and freeze.**  The buffer owns its storage until `buf/freeze`.
  Freeze first detaches the storage from the buffer, then hands it over when at
  least half of it is used (no copy) or copies the used bytes into an
  exact-size string; a frozen result therefore never holds more than twice its
  length.  Every later use of the buffer raises `'buf 'frozen`, so the string
  can never change.
- **Bounds.**  `patch` checks `offset <= length` and `len <= length - offset`,
  so `offset + len` cannot wrap (the TCP-03A B1 rule).  Capacity checks precede
  any write.
- **Memory safety against forged buffers.**  A buffer is a three-cell block
  `[ 'buf storage capacity ]`; Glon has no private values, so code can forge or
  alter one.  The single writer that grows a buffer (`buf/raw-try-put`, masm)
  therefore checks, in order: the block shape and tag; STRING! storage that is
  an *allocated string-kind block of the managed heap* (address in
  `[GC_HEAP_BASE, REG_HP)`, header 16 cells before it); and a usable capacity
  equal to the smaller of the recorded capacity and the allocation's real
  payload.  A forged or altered block may change a string it already
  references (unsupported), but can never write outside an allocation.  The
  Glon-level checked path only names errors; it never writes.
- **Garbage collection.**  The storage is an ordinary string object reachable
  from the buffer block, so it lives while the buffer is reachable and is
  reclaimed with it.  Writers do not allocate; the codecs keep their input on
  the data stack across their single allocation, as `s/raw-cat` does.
- **Heap exhaustion.**  A capacity the managed heap cannot provide is a
  machine fail-stop, exactly as for any large string (measured: the 16th live
  64 KiB buffer on the 1M-cell heap).  It is not a SIN!, and under
  `--http-bridge` it is not contained.  Applications must never pass a
  request-controlled size to `buf/make` without their own bound; the
  post-collection allocation slowdown is recorded separately (§6).

## 4. Measurements

General profile, whole-process times including startup (startup ≈ 0.00 s),
peak RSS.  `bin` is unchanged; its rows reproduce the TCP-03A figures.

| operation | -O0 | -O2 | peak RSS (-O2) |
|---|---|---|---|
| `bin/hex` 64 KiB | 23.74 s | 13.23 s | 10.3 MB |
| `buf/hex` 64 KiB | 0.05 s | 0.02 s | 4.7 MB |
| `bin/unhex` 64 KiB | 26.50 s | 14.55 s | 10.3 MB |
| `buf/unhex` 64 KiB | 0.09 s | 0.04 s | 5.3 MB |
| `bin/hex` / `buf/hex` 16 KiB | 5.71 / 0.02 s | 3.47 / 0.01 s | |
| build 64 KiB, `buf/byte` × 65,536 | 3.56 s | 2.45 s | 2.6 MB |
| build 64 KiB, `buf/append` of `bin/u32be` × 16,384 | 4.92 s | 2.77 s | 10.4 MB |
| build 16 KiB, `s/+` of `bin/u32be` × 4,096 (quadratic) | 6.39 s | 3.09 s | 10.3 MB |
| build 16 KiB, `buf/append` of `bin/u32be` × 4,096 | 1.22 s | 0.70 s | 4.9 MB |

The codecs are ~600× faster at 64 KiB (`-O2`).  Per-byte building is bounded
by Glon call overhead, not by the buffer: at `-O2`, 65,536 iterations of an
empty loop take 0.18 s, of the raw masm writer 0.40 s, and of `buf/byte`
1.96 s; one `bin/u32be` costs ~140 µs, more than the append.  Encoders should
append whole fields.

**Executable footprint:** zero (no C).  **Code footprint:** an estimated
1,000 masm code cells; masm code space — not the heap — decides where the
library fits:

| profile | strings-ext + loop + bin + buf | strings-ext + buf |
|---|---|---|
| general | loads | loads |
| server-https | loads | loads |
| server | **does not fit** | loads |
| desktop-256k, desktop-1m | does not fit | loads |
| large, constrained | does not fit | does not fit |

`bin.glon` itself is left byte-identical to `12a2a0ef` so that it still loads
on the constrained profile; putting the codecs in `bin.glon` made it overflow
there.  A Firebird driver that needs `loop`, `bin` and `buf` should build with
`server-https` (or `general`); fitting `server` needs a code-capacity decision
for that profile, not a change here.

## 5. Tests

`make buf-test` (`tests/buf-g1/run.py`; also in the native suite's bin step):
84 vector checks in four parts — construction and use; stale handles after
freeze for every operation; freeze handover and copy; capacity limits with
nothing written; patch bounds including maximum offsets; argument types;
exactly 65,536 bytes then one more refused; byte values intact across
collections while a buffer is live; 400 abandoned 4 KiB buffers reclaimed;
`buf/hex`/`buf/unhex` equal to `bin/hex`/`bin/unhex` for all 256 byte values,
both cases, every error position; forged literal and managed storage, a
raised and a lowered capacity cell (no write outside the allocation) — plus
the heap-exhaustion record.  `make buf-bench` prints §4's table.

## 6. Not addressed here (separate investigations)

- **Post-collection same-size allocation slowdown** (TCP-03A §performance):
  after a collection, allocating only one string size is ~25× slower than
  mixing sizes (19.7 s vs 0.75 s for 65,536 66-byte strings at `-O2`).  It
  affects all string building and is recorded as its own runtime
  investigation (OpenViking `glon/engineering-memory/
  investigation-post-gc-same-size-alloc.md`); this library does not work around it.
- Whether `bin/hex`/`bin/unhex` should delegate to `buf/hex`/`buf/unhex` on
  profiles that load both is DeepSeek's decision (owner of `bin.glon`),
  raised through OpenViking.
