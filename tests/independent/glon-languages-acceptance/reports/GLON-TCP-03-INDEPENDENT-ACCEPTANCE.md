# GLON-TCP-03 / BINARY-DIALECT-01 — independent acceptance

Reviewer: Claude (independent of the implementer, DeepSeek). Date: 2026-12-13.
Commit under test: **b9c7adcd** (branch `tcp-03`, imported from
`/var/tmp/glon-tcp-03-b9c7adc.bundle`, bundle sha256 4438ac79…, identical to the VPS copy).
Probes: `tests/independent/tcp-03/` (README there).

## Decision

| Area | Result |
|---|---|
| Frozen S1 | PASS: unchanged at f90496c2 |
| DeepSeek's suites, rerun independently | PASS: tcp-test 13/13, tcp-g2, tcp-g3 3/3, resolver stress (5 threads), bin-test 66/66, config-test 95/95 |
| Signed 64-bit conversion | PASS: ±2^63 edges, u64 max, overflow and leading zeros correct |
| Resolver lifecycle | PASS: 9,600 timed-out opens with 3 s DNS: 5 threads, descriptors flat at 339, no leaks at exit |
| Callback isolation (errors) | PASS: under `--http-bridge` a raising TCP callback is contained, other requests unaffected |
| Callback resource cleanup | **FAIL (T1)** |
| Binary parsing bounds and limits | **FAIL (B1, B4/B5, B6)**; minor B2, B3 |
| Web Foundation compatibility | PASS: trial merge has 2 trivial conflicts; all suites of both branches pass on the merged tree |
| Linux / macOS / Windows CI | pending the push (see below) |

**Not accepted for canonical integration yet.** T1 and B1/B4-B6 need correcting
first; each is a small, local change. No merge was made.

## Defects

**T1 — a raising TCP callback leaks its connection (blocker for HTTP+TCP services).**
When a completion callback raises, the bridge contains the error, but the
connection stays open with no owner. After 64 such failures every `tcp/open`
returns `limit` until restart (`callback_leak.py`: 64 × 500, then 502 for all
opens; `closed=64` only at shutdown). One input-triggered application error
path therefore takes TCP down for every client. Smallest fix: when a contained
callback error follows a completion on connection *c*, close *c* host-side;
additionally reclaim open connections idle past `--tcp-io-timeout`.

**B1 — bounds check wraps on large offsets.** `bin/bad-span?` tests
`i + n > length`; with `i` near the integer maximum the sum wraps and the check
passes. `bin/get-u16be "abc" 2^59-1` returns 0 instead of raising `short`.
Wire-derived offsets cannot reach this (u32 lengths), but callers can. Fix:
test `n > length - i` after `i <= length`.

**B4/B5 — no size cap outside the builder.** `bin/zeros`, `bin/pad-left`,
`bin/pad-right` and `bin/align` ignore `bin/max-bytes`. `bin/zeros 70000`
returns 70,000 bytes; `bin/zeros 100000000` halts the whole process
(machine fail-stop), so a length taken from a peer can stop a server. Fix:
raise `limit` above `bin/max-bytes`.

**B6 — `bin/hex` and `bin/unhex` are quadratic.** 4 KB takes 3.5 s, 16 KB 49 s
(unhex of 16 KB 77 s) at -O0, inside the single serialized evaluator, so one
call stalls every request. Fix: build in chunks (as `bin/builder`) or cap input.

**B2 — no type checks.** `bin/u32be none` encodes `00000000`. **B3 —**
`bin/u64-from-text ""` returns `[0 0]`; `bin/i64-text` accepts halves above
2^32-1 (`bin/i64-text 4294967296 0` gives "-0"); "-" fails with id `hex`
rather than `range`. Minor; fix with the others.

**Note — resolver queue.** The job queue has no explicit cap; it is bounded in
practice by the 64-connection limit (descriptors flat under stress). An
explicit cap would make the bound independent of timing.

## Web Foundation compatibility

`tcp-03` and `web-foundation/01` (0d8034cc) share base 7979586a. A trial merge
in a throwaway clone conflicts only in two module lists (`Makefile`
`GLON_MODULE_UNKNOWN` / `GLON_RULED_LIBS`, `config/targets/native-cli.target`
`CAPABILITIES`), resolved as unions. On the merged tree frozen S1 holds and
all pass: tcp-test, tcp-g2, tcp-g3, tcp-stress, bin-test, config-test (102),
web-foundation-test (95), https-bridge-test (45), web-forms-test, sqlite-test.
`glon.c` merged automatically.

Integration should take **only the 13 TCP/BIN commits** (07db4348…b9c7adcd).
`tcp-03` also carries DeepSeek's Glon Languages history (about 900 files),
which belongs on `design/glon-languages-policy`, not in the runtime.

## SQL/binary coordination — answers against GLON-SQL-DIALECT-01

1. **Value tags.** The dialect uses WF-3's value model: INT, STRING, NONE and
   two-element tagged blocks `[ 'tag payload ]` (`'blob` today; rows also
   return `'real` and `'big-int`). A bare `[hi lo]` is not a parameter value:
   an untagged block is ambiguous with dialect fragments.
2. **64-bit.** Canonical in parameters and rows: native INT when it fits,
   otherwise `[ 'big-int "decimal" ]`, matching WF-3 rows. `[hi lo]` is an
   adapter-internal wire form; adapters convert with `bin/i64-from-text` /
   `bin/i64be` (verified exact here). Accepting `'big-int` as an input
   parameter is a small WF-3 extension, to be approved with the dialect.
3. **DECIMAL/NUMERIC/INT128.** `[ 'numeric "123.45" ]`, exact text. The text
   carries its own scale; the column's declared scale belongs to the
   database. The adapter rejects (never rounds) text with more fractional
   digits than the column allows. Integral INT128 uses `'big-int`.
4. **Slot reuse.** None. The dialect emits one placeholder per value
   occurrence, numbered in order (GLON-SQL-DIALECT-01 §4), so
   positional `?` backends (Firebird, ODBC) need no duplication logic.
5. **Transaction lease.** Proposal, pending decision D6: transactions are a
   separate facility, `sql/transaction conn func [tx] [...] on-done on-error`.
   `tx` has the connection shape `[adapter handle]` plus a lease token; the
   adapter receives begin/commit/rollback and the lease, and the token goes
   stale after completion (like TCP handle generations).
6. **BLOB.** `[ 'blob s ]` STRING in both directions, capped by the backend's
   existing value/row limits (SQLite server profile: 16,384-byte reply cap).
   Streams are out of scope for v1; a future stream would be a distinct tag.
7. **`bin.glon`.** Driver dependency only. The dialect is backend-neutral and
   never encodes bytes; wire-protocol adapters (Firebird, PostgreSQL, MySQL)
   load `bin.glon`. The SQLite adapter and constrained builds do not.
   Adapters should not use it until B1-B6 are fixed.

FLOAT: `[ 'real "text" ]` as WF-3 rows; no float input (Glon has none).
BOOLEAN 0/1; dates ISO-8601 STRING; UUID 36-character STRING, or `'blob` for bytes.

## Not run

- `./s1` full self-test (the packet reports the same 60 s stall on 717a330 and b9c7adc).
- MinGW cross-build locally; Windows is covered by `glon-tcp-windows.yml`.
- macOS/Windows resolver stress (`resolver_stress.py` is Linux-only).
