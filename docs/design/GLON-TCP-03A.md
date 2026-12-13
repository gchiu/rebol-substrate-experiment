# GLON-TCP-03A — independent acceptance corrections

Status: corrected implementation on branch `tcp-03a` (base TCP-03 `b9c7adc`).
Claude's acceptance report is at OpenViking
`glon/engineering-memory/tcp-03-independent-acceptance.md` (report commit
`54ce3ef8` was not present in this checkout; the probes were reconstructed
from the report's exact cases). Frozen S1 unchanged. No Glon Languages or
Glon Worlds changes.

## T1 — connection ownership and callback failure

Every TCP completion now carries its opaque handle.  When a contained
callback error follows a completion, the host closes that connection:
the Glon module has already removed the request from its inflight table, so
without this the socket had no owner.  A raising callback therefore releases
its slot, repeated failures cannot exhaust the 64-slot table, and unrelated
connections are untouched.

A connection is host-owned from successful open until an explicit
`tcp/close`, a callback-failure close, or idle reclamation.  Idle means no
outstanding operation; the host closes it on the next pump after the smaller
of `--tcp-io-timeout` and the per-connection timeout (sweeping is lazy, so an
idle socket may remain until the next request/drain, but no new operation is
served on it).  A later operation on the
reclaimed handle is `SIN! 'tcp 'stale-handle`; it never reaches a dead fd.

Probe (`tests/tcp-g4`): 64 HTTPS requests whose TCP open callback raises,
then a read-callback failure, then 64 raising `set-timeout` callbacks (an
immediate completion); `/ok` opens again (slots free), `/hold-read` uses a
connection opened before the failures (unrelated connection preserved), and
an idle connection opened with a 300 ms timeout is reclaimed after 0.8 s.
All pass, including under ASan.

## B1 — bounds arithmetic

`bin/bad-span?` now checks `i <= length` and `n <= length - i` (and rejects
negative i/n), so `i + n` can never wrap.  A maximum offset such as
`576460752303423487` raises `SIN! 'bin 'short` before any read or slice.
Parser/read helpers use the same check.

## B2/B3 — argument validation and 64-bit halves

- Integer parameters require `INTEGER!`; `bin/u32be none`, `bin/zeros "3"`,
  `bin/hex none`, etc. raise `SIN! 'type`.
- `bin/u64be/le`, `bin/i64be/le`, `bin/u64-text` and `bin/i64-text` require
  each half in `0..2^32-1`.
- Empty numeric text is rejected: `u64-from-text ""`, `i64-from-text ""`
  and `i64-from-text "-"` raise `SIN! 'bin 'range`.
- `bin/parser` requires a string.

## B4/B5 — 64 KiB limits

`bin/check-size` rejects types, negatives and values above `bin/max-bytes`
(65,536) before allocation.  Applied to `zeros`, `pad-left`, `pad-right`,
`align`, `hex` input and `unhex` output.  `lp16`, `lp32` and `xdr` include
their prefix/padding in the result limit; the builder keeps its 32-chunk and
65,536-byte bounds and checks an oversized chunk before addition.  All
oversized cases raise `SIN!` instead of halting; the adversarial suite runs
to completion.

## B6 — hex performance and reusable construction

Cause: `bin/hex`/`bin/unhex` appended two characters/one byte at a time with
`s/+` inside a loop, copying the growing result each iteration — O(n²).
REBOL's binary precedents append to a mutable series; Glon strings are
immutable, so the reusable fix here is balanced concatenation:

- `bin/join-range` concatenates a bounded block of strings as a balanced
  tree (used by the packet builder);
- `bin/hex-range` and `bin/unhex-range` divide the input in half, convert
  64-byte leaves linearly, and combine the halves recursively.

Measured `-O0` (`make bin-bench`):

| Input | hex | unhex |
|---:|---:|---:|
| 1 KiB | 0.45 s | 0.84 s |
| 4 KiB | 1.58 s | 3.27 s |
| 16 KiB | 6.36 s | 13.57 s |
| 32 KiB | 12.77 s | 26.60 s |
| 64 KiB | 25.56 s | 53.45 s |

64 KiB/1 KiB ratios: **56.6x hex, 63.4x unhex** (a quadratic implementation
would be ~4096x).  Sixteen KiB improved from Claude's ~49/77 s to ~6.4/13.6 s.

## Test evidence

- `make tcp-test` 13/13
- `make tcp-g2-test` 5/5
- `make tcp-g3-test` 3/3
- `make tcp-g4-test` callback-failure, held-connection and idle probes PASS
- `make bin-test` 66/66 + 32 adversarial bounds/type/limit checks
- `make bin-bench` approximately linear
- `make config-test` 95/95; frozen S1 PASS
- ASan+LSan TCP-g4 and binary suites clean

## Adopted SQL/binary decisions

Claude's seven answers are adopted in
`GLON-BINARY-DIALECT-01-SQL-COORDINATION.md`: WF-3 value tags; native INT or
`['big-int "decimal"]`, with `[hi lo]` adapter-internal; `['numeric text]`;
one placeholder per value occurrence; transaction lease proposal pending D6;
`['blob s]` with backend caps; `bin.glon` is a driver dependency only, not
the dialect and not a constrained build.

## Build regression corrected

`contain_callback_sin` is declared for SEC/SQLite/TCP only, but the main()
assignment had been widened to FILE; this broke `MODULES=file,http` and
`https-g3a-test`.  The use guard now matches the declaration.  Verified:
`MODULES=file,http`, `file,http,loop`, and `file,http,net,loop` build.
