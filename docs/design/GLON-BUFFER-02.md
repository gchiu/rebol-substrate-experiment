# GLON-BUFFER-02 — buffer ownership and protocol operations

Status: implemented on branch `io-hardening/01` (after GLON-BUFFER-01,
9afbbba8) as `modules/buf.glon` (the builder) and `modules/buf-hex.glon` (the
hex codecs, now a separate optional module).  Tested by `make buf-test`: 166
vectors and the heap-exhaustion record.  Pure Glon over masm: **no C change,
no host id, no frozen S1 change, no change to `bin.glon`**.  Not merged into
the canonical runtime; independent acceptance is required.

It answers DeepSeek's review of GLON-BUFFER-01
(`docs/design/GLON-BUFFER-01-DEEPSEEK-REVIEW.md` on `firebird-wire-02`;
OpenViking `glon/engineering-memory/buffer-01-deepseek-review.md`): a forged
`[buf string cap]` block could grow, patch and freeze an ordinary immutable
string (ABCD → ABCDXY, HELLO → JELLO).

## 1. REBOL precedent

- **Mutable series** (REBOL/Core, Series; catalogue §13): a series is shared
  by reference and changed in place by `append`, `insert` and `change`.
  Ownership is not part of the model; `copy` avoids aliasing.
- **`protect`** (R3, `r3/docs/functions/protect`, read 2026-12-14): "protects
  string!, block!, and other series from modification (making them
  read-only.)"; `/deep` extends this to sub-series.  `unprotect` "Unprotects a
  series ... that was protected earlier with protect", so protection is a
  reversible flag on the series.
- **`handle!`** (R3, `r3/docs/datatypes/handle`): the page is a stub
  ("arbitrary internal object or value"); it documents an opaque type but
  not how it is created or used.  It is cited only as the existence of an
  opaque value type.

Departures:
- **Lifecycle as an irreversible kind.**  Freezing relabels the storage from
  the buffer kind to an ordinary string.  Nothing relabels it back, unlike
  `unprotect`.
- **No aliasing, by construction.**  A frozen string never changes, and no
  buffer can write one.
- **An opaque handle instead of a shared series reference.**  Only `buf/make`
  produces a buffer value.

## 2. Ownership design

**Mechanisms investigated.**
- **Opaque values:** `T_USER` values (tag 11) are the runtime's opaque
  objects. Glon code cannot construct one from blocks, strings or integers;
  the collector traces them as `[descriptor, count, fields...]`.
- **Allocation metadata:** each managed allocation has a 16-cell header. Only
  cells 0 (extent) and 1 (flags: allocated, mark, kind) are defined. The
  other 14 are unused today but reserved to the runtime, so buf stores nothing
  there.
- **Allocation kinds:** CTX 1, CLOSURE 2, RAW 3, FRAME 4, USER 5, STRING 6,
  BLOCK 7. Kind 0 is allocatable, never produced by the runtime for Glon
  values, and traced as a leaf, like a string.

**Representation.**
```
buffer  = USER object [magic "BUF1", 1, storage]       (only buf/make)
storage = kind-0 allocation, extent X from its header:
          [length, byte 1 .. byte X-18, capacity]      (capacity in the last
                                                        payload cell)
```
The storage is reachable only through the object field.  Public words never
return it.

**Lifecycle = the storage's kind.**
- **live:** kind 0.
- **frozen:** `buf/freeze` relabels the storage as kind STRING. The object
  keeps pointing at it, so a frozen handle is recognised (`'frozen 'buffer`)
  for as long as the handle exists, and its storage is never reclaimed or
  reused while the handle can see it.
- **dense or sparse:** a dense buffer (at least half full) hands the
  relabelled storage over as the string. A sparse one returns a copy of the
  bytes; its relabelled storage stays with the dead handle.

**The checks, made inside each privileged masm word.**
- `buf/raw-open b mode i` checks that b is a `T_USER` value in the managed
  heap, that its header says "allocated, kind USER", that the magic and field
  count match, and that it holds a STRING! in the managed heap. Then:
  - storage allocated kind 0 with `0 ≤ length ≤ recorded capacity ≤ real
    payload` is a live buffer;
  - storage allocated kind STRING is `-2`, frozen;
  - anything else is `-1`, not a buffer.
- `buf/raw-write storage off v n` repeats the storage check on its own (it
  never trusts its caller), so it refuses every ordinary string: literal,
  managed or frozen.

**Guarantees** (public words; tested in parts 5 and 6):

1. No buf operation writes an ordinary string, and a frozen string never
   changes.
2. No write leaves the storage allocation, and every stored byte is 0..255.
3. A forged buffer (any block, string or integer) is refused by every
   operation with `'type 'buffer`, before anything is written.
4. Bytes are copied in and out.  No public word returns a value that aliases
   a live buffer.
5. A buffer whose metadata is inconsistent (length or capacity outside the
   real allocation, wrong magic or count, storage swapped for a string or
   block) is refused (`'type 'buffer`, or `'frozen 'buffer` for a swapped-in
   string), not clamped.

**Privileged authority** (outside the guarantees, documented and tested):
- **`buf/raw-open b 0 0`** returns the live storage, an alias that later
  changes.
- **`buf/raw-write`** writes any live storage it is handed, without the
  upper-bound checks on v.
- **The unchecked core primitives** `block-at`, `block-len`, `get`,
  `bin/block-set!`, `s/raw-at` and `s/raw-slice` read or write raw cells of
  any value: buffer objects, storage and ordinary strings alike. `bin/block-set!`
  in particular can write any cell of any value. No library can defend
  against them. The buf guarantees hold for programs that do not use them on
  buffers. What the buf words still guarantee against such tampering is that
  they themselves never write an ordinary string or outside a storage
  allocation (guarantee 5).

## 3. Interface and error contract

```
b: buf/make 4096        ; capacity 1 .. 65,536
buf/append b "bytes"    ; a STRING!'s bytes
buf/byte b 0..255
buf/u16be b n  buf/u16le b n      ; 0..65,535, two bytes
buf/u32be b n                     ; 0..4,294,967,295, big-endian
buf/skip b n            ; reserve n bytes (0..65,536), written as zeros
buf/pad b k             ; zeros until the length is a multiple of k (1..256)
buf/patch b off "abcd"  ; overwrite bytes already written
buf/patch-u32be b off n ; overwrite four written bytes (a length word)
buf/at b i              ; byte i (0 <= i < length), copied out as an integer
buf/length b  buf/capacity b
buf/reset b             ; length 0; same storage and capacity
s: buf/freeze b         ; immutable STRING!; b is dead afterwards
;; modules/buf-hex.glon:
buf/hex s  buf/unhex h  ; whole-string codecs, = bin/hex / bin/unhex output
```
Every writer returns `b`.  **Errors** are recoverable SIN! values `'buf <class>
<operation>`, checked in this order, and nothing is written when one is raised:

1. `'type 'buffer`: not a buffer, or a corrupt one;
2. `'frozen 'buffer`: used after `buf/freeze`;
3. `'type <op>`: an argument of the wrong type;
4. `'range <op>`: a value or offset out of range;
5. `'limit <op>`: the bytes do not fit the capacity, or a size limit was
   exceeded.

`<op>` is the word's name (`'make 'append 'byte 'u16be 'u16le 'u32be 'skip
'pad 'patch 'patch-u32be 'at 'length 'capacity 'reset 'freeze 'hex 'unhex`).
The codecs raise `'hex 'unhex` for malformed hex (odd length or a non-hex
character).  Changes from 01:
- `'hex 'odd` and `'hex 'digit` are both now `'hex 'unhex`;
- the id after the class is the operation, not a reason;
- capacity errors name the operation, for example `'limit 'append`.

**Padding and reservation.**
- `buf/skip b n` appends exactly n zero bytes.
- `buf/pad b k` appends `(k − length mod k) mod k` zero bytes: XDR alignment
  is `buf/pad b 4`, and padding an aligned buffer adds nothing.
- Both write zeros explicitly, so storage reused by `buf/reset` (or, in
  general, a reused allocation) never shows earlier bytes. No storage byte is
  readable before it has been written: `buf/at` and `buf/freeze` cover only
  `[0, length)`, and every byte below the length was written by an append,
  skip, pad or patch.
- A reservation is filled later with `buf/patch` or `buf/patch-u32be`, which
  overwrite only bytes below the length (offset and count within
  `[0, length]`).

**Evaluated separately.**
- **`buf/reset`:** implemented. It reuses one buffer for consecutive packets
  of one connection without allocating, and is safe because the length is
  the only state.
- **`buf/at`:** implemented. It copies one byte out as an integer, so there
  is no alias.
- **`buf/slice`:** not implemented. A slice of a live buffer is either an
  alias, which breaks guarantee 4, or a copy, which needs an allocation inside
  the privileged writer. `s/slice buf/freeze b off len` already gives the
  copy after building, and `buf/at` covers inspection during building.

## 4. Packaging

- `buf.glon` needs strings-ext (`s/slice`) and the **general** or
  **server-https** profile, because of masm code space.
- The codecs moved to **`buf-hex.glon`**. With them, `buf.glon` no longer
  fitted beside DeepSeek's full Firebird driver on general.

  | Load beside strings-ext, loop, bin | general | server-https | server | constrained |
  |---|---|---|---|---|
  | `buf.glon` | yes | yes | no (needs 617, 298 free) | no |
  | `buf.glon` + `buf-hex.glon` | yes | yes | no | no |

  Beside `tcp`, `fb`, `firebird.glon` and DeepSeek's two packet benchmark
  libraries on general (VPS, `firebird-wire-02` b32ce3b), `buf.glon` loads
  with **41 cells to spare**; 01 left 292, and without buf 1,507 are free.
  `buf-hex.glon` does not fit there as well (it needs about 530 cells). The
  Firebird wire protocol is XDR, not hex, so the driver does not need it.
  Code space on general is now the binding constraint for further buf
  vocabulary beside the driver.
- **Hex output:** `buf/hex` accepts at most 65,536 input bytes and returns
  twice as many: **at most 131,072 bytes**. That is 131,072 heap cells, and it
  is allocated at once, so the output, not the input limit, bounds the
  memory used.
- **`bin.glon` stays independent of `buf.glon`** (DeepSeek's decision as its
  owner). The codecs are byte-identical; `buf/hex` is the large-payload fast
  path.
- The Makefile stages `bin.glon`, `buf.glon` and `buf-hex.glon` only when
  MODULES contains `loop`. None is loaded unless named.

## 5. Measurements

Whole-process wall-clock times, including startup (0.03 s on the VPS,
0.00 s locally); `-O2`, general profile.

**Firebird packet construction** (VPS, the same machine and harness shape as
DeepSeek's review numbers).

Libraries: strings-ext, loop, bin, tcp, fb, buf, `firebird.glon` and the
packet libraries, on `firebird-wire-02` b32ce3b. 01 is buf.glon at 9afbbba8.
The `fbt/` builders are DeepSeek's (`buf/append` of `bin/u32be`, `buf/byte`).
The `fbt2/` connect builder is the same packet written with `buf/u32be` and
`buf/pad`.

| case | `s/+` (driver) | 01 | 02, 01 vocabulary | 02, new words |
|---|---|---|---|---|
| connect packet (184 B) ×3,000 | 17.07 s | 15.03 s | 14.62 s | **8.65 s** |
| 4 KiB of u32be ×20 | 9.99 s | 3.89 s | 3.95 s | **0.95 s** |
| 16 KiB of u32be ×5 | 5.57 s (×1) | 3.81 s | 3.78 s | **0.95 s** |
| 64 KiB single append ×50 | — | 0.51 s | 0.53 s | — |
| 64 KiB `buf/byte` ×1 | — | 2.18 s | 2.56 s | — |

Peak RSS is 12.2–15.5 MB in every case, the same as 01. The 01 numbers were
re-measured in the same session; DeepSeek's review reported 16.1 / 14.0 /
9.9 / 3.6 / 5.7 / 0.73 s for the first four rows.

**Equality and live use.**
- **Byte equality:** the `fbt2/` connect packet is byte-identical to the
  driver's `fdb/connect-packet`.
- **DeepSeek's `tests/fb-buf-g1/packets.glon`:** 19/19 pass with 02 once its
  one `buf/hex` comparison is changed to `bin/hex`. `buf-hex.glon` is not
  loaded beside the driver; calling the unloaded `buf/hex` halts.
- **`run.py --live`:** passes with 02 (connect, SRP auth, attach, `SELECT 1`,
  commit, detach against the local Firebird 5 test server).

**Builder** (local WSL, `make buf-bench`, which now includes the protocol-word rows).

| case (64 KiB unless stated) | time | peak RSS |
|---|---|---|
| `buf/byte` ×65,536 | 2.50 s | 2.6 MB |
| `buf/u32be` ×16,384 | 0.73 s | 2.8 MB |
| `buf/append b bin/u32be i` ×16,384 | 2.88 s | 10.4 MB |
| 16 KiB: `buf/u32be` ×4,096 | 0.19 s | 2.4 MB |
| 16 KiB: `buf/append b bin/u32be i` ×4,096 | 0.71 s | 5.0 MB |
| 16 KiB: `s/+` chain ×4,096 (quadratic) | 3.22 s | 10.3 MB |
| XDR: 1,000 × (`u32be`, 3-byte `append`, `pad 4`) | 0.22 s | 2.7 MB |
| 1,000 × (`reset`, `skip 4`, `append`, `patch-u32be`) | 0.22 s | 2.5 MB |
| `buf/hex` / `bin/hex` | 0.04 s / 14.04 s | 4.9 / 10.3 MB |
| `buf/unhex` / `bin/unhex` | 0.04 s / 14.87 s | 5.4 / 10.3 MB |

The integer appenders avoid one temporary string per field: `buf/u32be` is
4× faster than `buf/append` of `bin/u32be`, with a quarter of the peak
memory.

Per-call cost:
- **During development:** the first 02 layout checked argument ranges in Glon
  wrappers, and was 3× slower per `buf/byte` than 01 (6.7 s against 2.2 s
  for 64 KiB on the VPS).
- **Final layout:** range checks are made in masm (`buf/raw-bound`, the sign
  checks in `buf/raw-write`) and the hot writers check the result inline.
  This brings `buf/byte` back to 01's cost (2.44 s against 2.45 s for 64 KiB
  locally), while every call now carries the ownership checks.
- **What remains:** Glon call overhead still dominates per-byte building.
  Append whole fields.

## 6. Aggregate memory exhaustion

The individual limit (65,536 bytes a buffer) does not bound the total.

**How much the heap holds.**
- **Cell sizes:** each byte is one 8-byte heap cell, and a buffer of capacity
  c takes about c + 34 cells with headers.
- **Heap size:** the managed heap is about 1M cells on both general and
  server-https. The profiles differ in the loader heap, not the managed heap.
- **Measured** (`make buf-test`'s record plus the probes below, both
  profiles identical): live buffers kept until the fail-stop.

| kept live at once | count before the fail-stop |
|---|---|
| 1 KiB buffers | 732 |
| 4 KiB buffers | 233 |
| 16 KiB buffers | 62 |
| 64 KiB buffers | 15 |
| 64 KiB frozen strings | 15 |
| 64 KiB frozen + its 128 KiB hex | 5 |
| 300 × (64 KiB buffer → freeze → hex), none kept | no failure (collected) |

So about 1 MB of live bytes in total, shared with everything else the program
holds. Exhaustion is a **machine fail-stop** (`halted`, no SIN!), as for any
large string; it is not specific to buf.

**Risk.** Buffers are collected when unreachable, so the risk is what a
program keeps alive at once:
- buffers or frozen packets retained per connection or per request;
- hex output (2× its input);
- request-controlled sizes. A capacity taken from a peer's length field, for
  example, lets one request ask for 64 KiB.

The HTTP evaluator is serialized, so only the current request's working set
and whatever the application retains are live. A Firebird connection's
packets are built and sent one at a time.

**Recommendations** (application budgets, not library changes):

1. **Never size a buffer from untrusted input** without the application's
   own bound below `buf/max-bytes`.
2. **Budget live bytes per process:** keep the sum of retained buffers,
   frozen packets and hex outputs under about a quarter of the managed heap
   (about 256 KiB) on general and server-https, leaving the rest for the
   application's ordinary data.
3. **Prefer reuse:** use one buffer per connection with `buf/reset`, rather
   than retaining packets.
4. **Plan for the fail-stop:** a recoverable allocation failure (a SIN!
   instead of a halt) needs a runtime allocator change and is outside this
   library. It belongs with the allocator investigations
   (`investigation-post-gc-same-size-alloc.md`); until then, supervised
   services restart.

## 7. Tests (`tests/buf-g1`, 166 vectors)

- **part1:** construction; every operation after freeze (`'frozen 'buffer`,
  before argument errors); freeze handover and copy; capacity limits naming
  the operation.
- **part2:** u16be, u16le and u32be at their edges and against `bin/u32be`;
  skip and pad zero-filled over reset storage; pad edges (empty, 256,
  aligned); patch and patch-u32be ranges and types; `buf/at`.
- **part3:**
  - the error contract (class and operation) and the not-a-buffer cases,
    including the magic as an integer;
  - the 64 KiB maximum;
  - garbage collection during construction, with live and frozen buffers
    abandoned;
  - a frozen handle surviving 200 allocations, its string intact.
- **part4:** `buf/hex` and `buf/unhex` against bin for all 256 byte values,
  and the 131,072-byte output.
- **part5:**
  - forged blocks around managed and literal strings, refused by append,
    byte, u32be, skip, patch, patch-u32be, reset, freeze and at, with ABCD
    and HELLO unchanged;
  - aliases: append and patch copy, frozen results stay fixed;
  - the privileged words: `buf/raw-write` refuses literal, managed and frozen
    strings, and `buf/raw-open` is a live alias.
- **part6:** tampering through `bin/block-set!`:
  - the storage field swapped for a string or a block;
  - the magic or field count altered;
  - the capacity raised past the allocation, or below the length (refused,
    nothing written);
  - the capacity lowered (applies);
  - the length set past the room or negative (refused), then restored.
- **exhaust.glon:** the fail-stop after the 15th live 64 KiB buffer.
