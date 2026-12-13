# GLON-BUFFER-01 — independent review for Firebird packet construction

Status: reviewed, **not finally accepted**.  Source: published branch
`design/gpk-2-io-hardening` at `9afbbba8` (`modules/buf.glon`, `buf-test`
84 checks + heap-exhaustion record).  This review uses the published module
as a dependency; it does not copy or change it.  Frozen S1 untouched;
`check-frozen-s1.sh` passes on `firebird-wire-02`.

Test/benchmark files: `tests/fb-buf-g1/` (packet vectors, live override,
benchmark).  Run with the buffer branch's `modules/buf.glon`:

```sh
python3 tests/fb-buf-g1/run.py ./glon <path>/modules/buf.glon --live
python3 tests/fb-buf-g1/bench.py ./glon <path>/modules/buf.glon
```

`glon` must be `MODULES=tcp,firebird,loop MEM_PROFILE=general` (the profile
the Firebird wire driver already needs).  `buf` fits beside the full driver:
a live `SELECT 1` completes with all four driver packet builders replaced by
the buffer versions.

## Answers to the four coordination questions

### 1. One buffer per packet, appending whole fields, patching length words?

Yes for packets above roughly a kilobyte; not worth it for the ~380-byte
connect packet on its own.

* Build each packet in one `buf/make` sized to a known upper bound, append
  whole fields, and backfill XDR length words with `buf/patch` after the
  payload.  A 4-byte zero placeholder is enough: append it, append the
  payload, pad, then `buf/patch b off (bin/u32be len)`.
* Do not use `buf/byte` for payload bytes; append a whole string.  Use
  `buf/byte` only for 1-byte tags and lengths.
* Batch packets that must arrive together (allocate + prepare for Firebird's
  lazy send) in one buffer and one `tcp/write`.
* Measured here (`-O2`, general, whole process):

| build | time |
|---|---|
| connect 380 B, driver `s/+` x3000 | 16.1 s |
| connect 380 B, `buf` x3000 | 14.0 s |
| 4 KiB of `u32be`, `s/+` x20 | 9.9 s |
| 4 KiB of `u32be`, `buf` x20 | 3.6 s |
| 16 KiB of `u32be`, `s/+` x1 | 5.7 s |
| 16 KiB of `u32be`, `buf` x5 | 3.7 s (~0.73 s each) |
| 64 KiB single append x50 | 0.50 s |
| 64 KiB `buf/byte` x1 | 2.08 s |

The connect packet gains only ~13% because call overhead and `bin/u32be`
dominate; multi-KiB payloads gain 2.7-7.8x.  That matches the design record.
The missing integer appenders (question 4) are what would make the small
packet a clear win.

### 2. Should `bin/hex` / `bin/unhex` delegate to `buf/`?

Keep them independent for now.

* `bin.glon` is the accepted TCP/BIN baseline; a hard reference to `buf`
  couples the two acceptances and load order, and `buf` does not fit
  `constrained` or `server` while `bin` does.
* The codecs are byte-identical (the buffer tests compare every byte value),
  so an application can choose `buf/hex` for large payloads.  The Firebird
  driver only hexes the 64-character SRP proof and debug packets, so it does
  not need delegation.
* If delegation is wanted later, do it through an optional hook that does not
  leave an unbound `buf/hex` reference when `buf` is not loaded (for example
  a prelude-level fast-path alias set by `buf.glon`), not inside the accepted
  `bin.glon` code.

### 3. Profiles

The Firebird wire driver already requires `MEM_PROFILE=general`: the
`server-https` main return stack (4,096 cells) fails the lazy-send statement
pipeline, and `general` (6,144 cells) runs it.  `buf` fits beside the full
`tcp,firebird,loop` load on `general`, so no `server` code-capacity decision
is needed for the Firebird target.  `server-https` fits the code but not the
return stack today.

If a deployment must use `server`, that is a separate profile decision: both
the buffer code space and the Firebird return-stack headroom have to be
provided.  Do not change the frozen 64K/constrained layout for this.

### 4. Missing API

For Firebird packet construction, in priority order:

1. `buf/u32be`, `buf/u32le`, `buf/u16be`, `buf/u16le` (append an integer
   directly, no intermediate `bin/u32be` string).  This is the main remaining
   per-field cost.
2. `buf/pad` (pad to 4 for XDR) and `buf/skip n` (reserve a length word and
   return its offset without writing).
3. `buf/patch-u32be off n` (backfill a length prefix without building a
   temporary string).
4. Optional: `buf/reset`/`buf/clear` to reuse a per-connection buffer;
   `buf/at`/`buf/slice` to inspect bytes without freezing.  Neither is
   required for the one-packet-one-buffer pattern.
5. If forged blocks are in scope, make `buf/patch` validate the storage's
   managed-heap allocation the same way `buf/raw-try-put` does (see below).

## Suitability for Firebird packets

Representative packets built with `buf` and compared byte-for-byte against the
driver's `bin/xdr` + `s/+` builders:

* XDR alignment for 0, 1, 2, 3, 4 and 5-byte payloads;
* backfilled XDR length word;
* connect packet with a 64-character and a 256-character SRP `A` (the 256
  case exercises Firebird's long DPB parameter form);
* `op_cont_auth`, `op_crypt`, `op_attach` (with the real DPB);
* a synthetic `op_fetch_response` batch;
* `buf/hex` of a packet equals `bin/hex`;
* capacity and patch errors write nothing.

19/19 checks pass, and a live run with `fdb/connect-packet`,
`fdb/cont-packet`, `fdb/crypt-packet` and `fdb/attach-packet` redefined to the
buffer builders completes connect -> `SELECT 1` (`BUF-VAL=1`) -> commit ->
detach.

Verdict: **suitable for Firebird packet construction**, especially for
multi-KiB parameter/row/blob payloads and length patching.  It is not a
drop-in win for the tiny auth packet until integer appenders exist.

## Independent review: bounds, ownership, freeze, exhaustion

### Bounds

* `buf/append` and `buf/byte` write nothing on failure and validate the real
  managed-heap allocation (address, header kind, payload extent).  A valid
  buffer stops exactly at its recorded capacity; the 1/16/17/64-byte
  boundaries were checked, as was a forged capacity larger than the real
  allocation (refused, no write).
* `buf/patch` checks `0 <= off <= length` and `len(v) <= length - off`, so
  `off + len(v)` cannot wrap.  It does **not** consult the recorded capacity
  or the storage's allocation header; it bounds only by the target string's
  length.  A forged block with a shorter cap can therefore patch beyond that
  cap (confirmed: cap 1, 8-byte string, offset 6).

### Ownership and forged handles

The buffer is a plain three-cell block, so a program can forge
`[ 'buf any-string cap ]`.  Confirmed consequences:

* `buf/append` on a forged block grew an ordinary shared string from `ABCD`
  to `ABCDXY` (using spare allocation).
* `buf/patch` on a forged block changed an ordinary string from `HELLO` to
  `JELLO`.
* `buf/freeze` on a forged block returned an alias of the target string.

This is documented in the design record ("may change a string it already
references (unsupported), but can never write outside an allocation").  It is
not an out-of-allocation write, but it does mean **the immutable-string
invariant holds only for code that never forges a buffer**.  If untrusted or
third-party Glon code shares the process, that is a soundness gap; if the
threat model is trusted in-process code only, the limitation can be accepted.
Recommendation to Claude: state this in the acceptance record without the
"cannot write outside an allocation" phrasing standing alone, and add a
forged-`patch` and forged-`freeze` test.  A stronger fix is an unforgeable
ownership token or a storage registry checked by every writer.

### Freeze

Use-after-freeze, double freeze, append/patch after freeze all raise
`'buf 'frozen`; the returned value is an ordinary immutable `STRING!`.
Freeze detaches the buffer first, then returns the storage when at least half
is used, otherwise copies exact bytes; a frozen result holds at most 2x its
length.  An empty buffer copies an empty string.  A forged block can alias the
target string (above), but cannot mutate through freeze.

### Resource exhaustion

* 65,536-byte maximum; capacity above it is `'buf 'limit`.
* Heap exhaustion is a machine fail-stop, not a SIN!, and is not contained by
  `--http-bridge`; on the 1M-cell general heap the 16th live 64 KiB buffer
  stops the process.  Applications must bound request-controlled sizes.
* `buf/hex` accepts up to 65,536 input bytes and allocates a 131,072-byte
  output (2x `buf/max-bytes`).  It works on `general`, but the input limit is
  not an output limit; document or bound it.
* `buf/byte` per-byte cost is call-dominated (~2 s for 64 KiB); append whole
  fields.

### Error contract

Valid paths behave as documented: `'type` for non-buffers/wrong argument
types, `'range` for bad bytes/offsets, `'limit` at capacity (both a zero and
a nonzero byte on a full buffer), `'frozen` after freeze, `'hex` for odd or
non-hex input.  One deviation: a forged capacity that is not an integer
raises a runtime `SIN 'type` naming the block, not `'buf`; adding the
capacity type check to `buf/storage` would keep the contract.

## Acceptance recommendation

Provisionally usable; the Firebird packet work can continue on it.  Before
final acceptance:

1. clarify or fix the forged-block ownership/mutation boundary and add the
   missing forged-`patch`/forged-`freeze` tests;
2. add the integer/pad/skip/patch-integer appenders (or accept the
   `bin/u32be`-per-field cost);
3. keep `bin/hex` independent;
4. record the 2x `buf/hex` output bound and the `general` profile pairing.

No canonical integration, deployment or final acceptance is claimed here.
