# GLON-TCP-03A — independent re-acceptance

Reviewer: Claude (independent of the implementer, DeepSeek). Date: 2026-12-13.
Branch under test: **`integration/tcp-bin-03a` at 12a2a0ef** (code/test
fce58abc), imported from `/var/tmp/glon-tcp-bin-03a.bundle`
(sha256 d1ded119…, identical to the VPS copy).
Probes: `tests/independent/tcp-03a/` (new) and `tests/independent/tcp-03/`
(original, rerun unchanged).

The packet's line "Independent re-acceptance: ACCEPT at 02fcc21" is not this
reviewer's decision; this report is the independent re-acceptance.

## Decision

**ACCEPTED for Firebird development** on this branch: every TCP-03 finding is
corrected and verified. **Not yet accepted for canonical integration**: T2
(new, one line) must be fixed and the cross-platform CI must pass. No merge was
made.

| Area | Result |
|---|---|
| History | PASS: 22 commits on 7979586a; only TCP/BIN/HTTP files, no Glon Languages files |
| Frozen S1 | PASS: unchanged at f90496c2 |
| DeepSeek's suites | PASS: tcp 13/13, tcp-g2, tcp-g3 3/3, tcp-g4 (2), resolver stress (5 threads), bin 66/66 + adversarial, config 95/95 |
| Original probes (54ce3ef8) | PASS: B1-B5 raise; 100 MB zero-fill raises `limit`; 70 raising callbacks leave TCP usable; resolver 9,600 timed-out opens, 5 threads, descriptors flat |
| Connection ownership | PASS with limitation F1 (below) |
| ASan + UBSan + LeakSanitizer | PASS: tcp-g1, tcp-g2, tcp-g4, bin suites and probes, callback-leak and ownership probes; server exits 0 with no reports |
| Web Foundation compatibility | PASS: trial merge with web-foundation/01 conflicts only in three module lists; all suites of both branches pass on the merged tree |
| Composed builds | **FAIL (T2)** |
| Cross-platform CI | pending the push |

## Verification details

- **T1.** Every completion now carries its handle; a contained callback error
  closes that connection. `callback_leak.py`: 70 raising callbacks, then
  `/echo` 200. Under ASan the server exits 0 with no sanitizer reports.
- **Ownership** (`ownership.py`, `--http-bridge`): a connection held in a
  global across HTTP requests is reused after 0.5 s idle; after 2.5 s idle with
  a 1 s timeout it is reclaimed, and the later write raises (no crash).
- **B1-B6.** Bounds use `i <= length` and `n <= length - i`; types checked;
  empty decimal text and out-of-range halves rejected; zeros/pad/align/hex/
  lp/XDR/builder capped at 65,536 bytes before allocating. Hex is now
  divide-and-conquer and no longer quadratic.

## Defects and limitations

**T2 — TCP-enabled HTTP servers halt if the application does not use TCP
(integration blocker; present since TCP-02, 732a4533; missed in the TCP-03
review).** `pump_async` drains TCP whenever `tcp_service` exists, but
`tcp/take-request` is only defined once `tcp.glon` is loaded, which happens
only when a source file mentions `tcp/`. In a `file,http,tcp,loop` build an
HTTPS application without TCP halts in `tcp/take-request` on its first
request and the server stops (`file_callback.py` on that build). The main
loop already guards with `tcp_loaded`. Fix: `if (tcp_service && tcp_loaded)`
in `pump_async`.

**F1 — idle limit capped by `--tcp-io-timeout` (Firebird design item, not a
blocker).** The sweep uses `min(--tcp-io-timeout, per-connection timeout)`,
so an application cannot keep a connection idle longer than the global I/O
timeout (default 30 s), even by asking for a longer per-connection timeout.
One setting serves as both operation timeout and idle limit. A pooled
Firebird driver must reconnect after reclamation or keep connections busy;
a separate idle timeout (or an explicit keep flag) would be cleaner.

**F2 — file callback failures stop the HTTPS server (pre-existing).** File
replies (`io/reply`) bypass the shared `callback_outcome` used by sec, sqlite
and tcp. A raising `file/read` callback ends the request with "service drain
failed" and the server exits (rc 2), with or without `--http-bridge`. 76f5c4cc
correctly narrowed the containment flag to the builds that declare it, which
leaves file containment absent, as before.

## Callback containment: should it be unified?

Yes. Each asynchronous service has its own failure path:

| Service | Raising callback under `--http-bridge` | Resource release |
|---|---|---|
| sec, sqlite | contained (`callback_outcome`) | per-request statement cleanup (WF-3) |
| tcp | contained | connection closed (T1) |
| file | **server stops** | not applicable |

Recommendation: one rule for every service, enforced in one place: an
uncaught SIN! in any completion callback is contained under the bridge, the
owning request receives 500 if it has not responded, and the service releases
the resource named by that completion. File replies should go through
`callback_outcome`, and the failure should release the open file or stream.
Machine halts (heap exhaustion) remain process-fatal; that is the separate
allocator issue. This is a small change in `glon.c`, not a redesign, and it
applies to Firebird, which composes TCP with file and SQLite.

## Binary performance

Measured at -O2 (MODULES=loop, general profile), `perf_o2.sh`:

| | 1 KiB | 16 KiB | 64 KiB | peak RSS |
|---|---|---|---|---|
| `bin/hex` | 0.20 s | 3.3 s | 13.3 s | 10.4 MB |
| `bin/unhex` | 0.43 s | 6.9 s | 29.9 s | 10.3 MB |
| masm one-allocation prototype | <0.01 s | 0.01 s | 0.02 s | 4.8 MB |

-O2 is only about 2x faster than DeepSeek's -O0 figures (25.0 s / 53.1 s),
because the time is spent in the Glon evaluator, not in C. The cost has three
parts:

1. **Per-byte evaluation.** The checked `s/at` costs about 46 us per call
   against 6.7 us for the unchecked `s/raw-at`, and a loop iteration with a
   counter costs about 6 us. Each byte of hex runs several checked calls,
   allocations and two `s/+`.
2. **Copying.** The masm copy itself is cheap (about 0.1 us per byte for a
   1,026-byte join); divide-and-conquer still copies each byte log2(n) times.
3. **An allocator pattern (separate runtime finding).** After the first
   collection, allocating only 66-byte strings costs about 25x more than
   allocating them interleaved with 1-byte strings (19.7 s against 0.75 s for
   the same 65,536 allocations of 80-cell blocks). The first-fit scan with the
   MEM-2/3 hint degrades when every block has the same size; the scan-from-base
   build is slower still (26.8 s). This affects all string building, not only
   `bin.glon`, and should be investigated in the runtime, not worked around
   here.

The masm prototype (`raw_hex_prototype.glon`, measurement only) allocates the
output once and fills it in place. Its output is byte-identical to `bin/hex`
for all 256 byte values over 64 KiB, and it is about 600x faster.

**REBOL comparison.** REBOL's `binary!` is a mutable series: `append`,
`insert` and `change` write into a buffer that grows in place, and `enbase` /
`debase` are natives that convert a whole series in one pass. Ren-C adds
`enbin` / `debin`, a small dialect for fixed-width integer encodings
[recalled; to verify before a design relies on it]. Glon's strings are
immutable by design (safe sharing, no aliasing), so every append allocates and
copies.

**Recommendation: yes, an optional bounded byte builder would help, in two
parts, without frozen S1 changes and without moving protocol parsing into C.**

- *Bulk masm transforms* for whole-string codecs (hex, unhex, later base64),
  written like `s/raw-cat`: one allocation, one masm loop, bounded by
  `bin/max-bytes`. This alone removes the hex/unhex concern.
- *A bounded builder* (`buf/make cap`, `buf/append`, `buf/byte`,
  `buf/freeze`): one private buffer allocated at capacity (at most 65,536
  bytes), filled by masm writes, then frozen once into an ordinary immutable
  string, after which the buffer refuses further writes. Strings stay immutable
  for everyone else. It replaces `s/+` chains in frame builders and avoids the
  same-size allocation pattern. Per-byte appends still pay the evaluator's call
  cost, so bulk appends are its main benefit.

Protocol framing and parsing stay in Glon (`bin.glon`, the Firebird module);
only byte movement is in masm, as with the existing string primitives.

## Firebird: blockers and longer-term work

| Item | Classification |
|---|---|
| T1, B1-B6 | fixed; no longer blocking |
| T2 | blocks canonical integration (one line); does not block a Firebird driver, which loads tcp.glon |
| F2 file containment / unified containment | should be fixed before a Firebird-backed server is deployed; not needed to start driver development |
| F1 idle limit | design decision for pooled connections; reconnect-on-stale works now |
| Hex/unhex speed | not a blocker: the Firebird wire protocol is XDR binary, not hex |
| Bulk masm codecs, byte builder | longer-term improvement |
| Same-size allocation pattern | longer-term runtime investigation |
| Real Safari, `./s1` stall, MinGW local build | unchanged, out of scope |

## Web Foundation compatibility

Trial merge of `integration/tcp-bin-03a` into `web-foundation/01` (0d8034cc)
in a throwaway clone, no branch: conflicts only in `Makefile`
(`GLON_MODULE_UNKNOWN`, `GLON_RULED_LIBS`) and
`config/targets/native-cli.target` (`CAPABILITIES`), resolved as unions.
Frozen S1 holds; all pass: tcp 13/13, tcp-g2, tcp-g3, tcp-g4, resolver stress,
bin + adversarial, config 102, web-foundation 95, https-bridge 45, web-forms,
sqlite.

## Not run

- Cross-platform CI (Linux, macOS, Windows): needs the branch on GitHub.
- macOS/Windows resolver stress and ASan (Linux only here).
- `./s1` full self-test (unchanged 60 s stall, as reported in TCP-03).
