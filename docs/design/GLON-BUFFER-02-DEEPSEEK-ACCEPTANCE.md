# GLON-BUFFER-02 — independent acceptance for Firebird

Status: **accepted for Firebird packet construction**, with two documentation
caveats and one evidence gap.  Not merged into the canonical runtime.  Frozen
S1 unchanged.

## Source and evidence gap

Claude's record says GLON-BUFFER-02 is commit `58b17fd2` on `io-hardening/01`.
That commit is **not published**: origin has only `design/gpk-2-io-hardening`
at `9afbbba8`, and no local object store, bundle or exported tree contains
`58b17fd2`.  The implementation reviewed here is Claude's benchmark export at
`/home/graham/.cache/agent-tmp/buf02bench.Aqbl/`:

* `buf-02.glon` (326 lines; the 02 `modules/buf.glon`);
* `buf-hex.glon` (104 lines; the relocated codecs);
* `benchlib2.glon` and the 02 benchmark outputs.

The exact 166-check suite in `tests/buf-g1` parts 1-6 is therefore **not
available** and was not run.  The old 84-check suite targets the 01 API and is
not applicable.  Acceptance below rests on the published module plus an
independent 77-check audit, the 19 Firebird packet checks, 7 `buf-hex` checks,
live Firebird tests, code-space probes and live-buffer headroom.  A bundle of
`58b17fd2` is needed to close the 166-check item.

## Corrections verified

* **Forged buffer values.**  The old `[buf string cap]` block is refused by
  every public word with `'buf 'type 'buffer`.  `ABCD` and `HELLO` are no
  longer changed by `buf/append`, `buf/patch` or `buf/freeze`.  A block that
  carries the magic value but is not a `T_USER` object is also refused.
* **Opaque handle.**  A buffer is a `T_USER` object `[magic, 1, storage]`;
  storage is a kind-0 allocation `[length, bytes..., capacity]`.  Public words
  re-check the object, storage kind, length and capacity on every call.
* **Aliasing and irreversible freeze.**  `buf/freeze` relabels the storage
  kind from live (0) to STRING (6) and returns it (or an exact-size copy);
  the handle keeps pointing at the frozen storage.  Append, reset, patch,
  `buf/at`, `buf/length` and a second freeze all raise `'buf 'frozen
  'buffer`; the frozen string stays unchanged.  Both the half-full handover
  and the copy path were checked.
* **Altered metadata.**  A privileged `bin/block-set!` that sets the storage
  length beyond capacity is refused by the next public word with `'type
  'buffer`, and nothing is written.  Replacing the storage with an ordinary
  string is refused as `'frozen` (a STRING storage is the frozen state), not
  silently accepted.  A forged header extent is refused in the observed case;
  see the caveat below.
* **Capacity.**  1-, 4- and 65,536-byte capacities were exercised.  A full
  buffer rejects the next append/byte with `'limit`, the length is unchanged,
  patch at/over the length is `'range`, and a 65,536-byte buffer holds 65,536
  bytes.
* **Integer append and patch.**  `buf/u16be`, `buf/u16le`, `buf/u32be` are
  byte-identical to `bin/u16be`, `bin/u16le`, `bin/u32be` for 0, 1, 255, 256,
  65,535, 65,536 and 4,294,967,295; overflow/negative values raise `'range`
  naming the operation.  `buf/patch-u32be` equals `buf/patch` with
  `bin/u32be` and backfills a length word.
* **Reset and zero-filling.**  `buf/reset` sets length 0; `buf/at` at 0 is
  `'range`; a later append/freeze exposes only the new bytes (no stale
  prefix).  `buf/skip` and `buf/pad` write zeros; `buf/pad` aligns to a
  multiple and rejects 0/257; an empty reset freeze is empty.
* **Allocation reuse and GC.**  A retained frozen string survives 60 x 1 KiB
  and 60 x 4 KiB allocation/freeze churn; 60 abandoned 4 KiB buffers are
  reclaimed and a later buffer works.  No stale handle was observed.
* **Public vs privileged access.**  `buf/raw-open b 0 0` returns the live
  storage alias; `buf/raw-write` is the privileged writer; `block-at`,
  `bin/block-set!` and `s/raw-*` can read or alter raw cells.  Public words
  never expose the storage.  Two caveats:
  1. A **valid live storage** swapped into another handle by privileged
     `buf/raw-open` + `bin/block-set!` is accepted and aliases the second
     buffer.  The record's "swapped storage is refused" is true for a
     frozen/ordinary/invalid storage, not for a valid live one.  This is
     outside the public guarantee but should be stated precisely.
  2. The capacity check derives the real payload from the GC header extent.
     Privileged mutation of the **GC header** makes that check circular and
     can break the heap; public code cannot reach the storage, so the public
     guarantee holds, but "checks the storage itself" should not be read as
     defending a forged GC header.

## Firebird adoption

* `tests/fb-buf-g1/packets.glon` line 121 now uses `bin/hex` (the 02
  `buf.glon` no longer carries the codecs).
* The packet builders use the 02 protocol words: `buf/u32be`, `buf/pad`,
  `buf/skip` and `buf/patch-u32be`.  The four driver packets are byte-identical
  to `fdb/connect-packet`, `fdb/cont-packet`, `fdb/crypt-packet` and
  `fdb/attach-packet`, including a 256-character SRP `A` (long DPB form), and
  the 16-row fetch batch.  19/19 checks.
* `modules/firebird-buf.glon` is an optional adapter that replaces the four
  packet builders with one-buffer 02 builders.  It loads after
  `modules/firebird.glon` and `modules/buf.glon`; the core driver keeps its
  `s/+` builders and still loads without `buf`.
* Live: connect -> SRP256 -> ChaCha64 crypt -> attach -> transaction ->
  `SELECT 1` -> commit -> detach passes with the adapter and with the inline
  test override; the four `fb-wire-g1` scenarios (including DDL/insert/select
  and wrong-password/Arc4/stale refusals) pass.
* `bin.glon` has no `buf` reference and `bin-test` remains 66/66.

### Measurements (-O2, general, whole process)

| case | s/+ | buf-02 |
|---|---|---|
| connect 380 B x3000 | 16.47 s | 8.88 s |
| 4 KiB u32be x20 | 9.88 s | 0.94 s |
| 16 KiB u32be | 5.58 s (x1) | 0.93 s (x5, ~0.19 s each) |
| 64 KiB single append x50 | | 0.56 s |
| 64 KiB buf/byte x1 | | 2.58 s |

**Code space:** with `tcp,firebird,loop`, `buf`, `firebird.glon` and either
the benchmark libs or `firebird-buf.glon`, the runtime reports **41 cells
free** below the 18,176 limit (an 8-pair masm probe needs 43).  This
independently matches Claude's 41.  `buf-hex.glon` does **not** fit: its first
block needs 224 cells, so the Firebird path keeps `bin/hex`.

**Live-memory headroom** (full driver + buffer path, 1M-cell general heap):
`925 x 1 KiB` live, `62 x 16 KiB`, `14 x 64 KiB`; the next step halts
(1 KiB at 950, 16 KiB at 63, 64 KiB at 15).  Claude's buf-alone record is
732 / 233 / 62 / 15; the 16 KiB and 64 KiB figures agree within the driver's
base usage.  Retained buffers, packets and hex should stay under about
256 KiB per process; reuse with `buf/reset`.

## Verdict

The public ownership, freeze, metadata, capacity, integer, reset and GC
guarantees are verified; the 01 forged-block/immutable-string defect is
corrected.  Accept `GLON-BUFFER-02` for Firebird packet construction and the
optional `firebird-buf` adapter, subject to:

1. documenting the two privileged-access caveats above (valid live storage
   swap accepted; forged GC header outside the guarantee);
2. running Claude's 166 checks from a bundle of `58b17fd2` when it is
   available.

No canonical merge, deployment or final runtime acceptance is claimed.
