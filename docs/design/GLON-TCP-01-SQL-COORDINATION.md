# GLON-TCP-01 — binary and datatype coordination with GLON-SQL-DIALECT-01

Status: coordination note, 2026-12-12. No dialect code changed.
Related: `GLON-TCP-01.md`,
`viking://resources/glon/engineering-memory/sql-dialect-01.md`.

## Boundary

TCP is byte-transparent. `tcp/read` returns bytes; `tcp/write` accepts bytes;
the host never interprets SQL, types, XDR or protocol frames. The SQL dialect
and the future Firebird adapter own all encoding above this stream.

The dialect proposal already separates SQL text fragments from parameter slots
and uses a backend-neutral adapter with a transaction lease. TCP does not
affect that boundary.

## Proposed binary module (next increment)

A `bin` module should provide, in Glon:

- `bin/u8`, `u16be/le`, `u32be/le`, `u64be/le`, `i32be/le`, `i64be/le`;
- 4-byte XDR length + bytes + zero padding (`bin/xdr-buffer`, `xdr-string`);
- bounds-checked `bin/get-*`;
- `bin/hex-decode`/`hex-encode`;
- a bounded packet builder (preallocated block + `block-set!` or host
  builder), avoiding `s/+` quadratic assembly.

TCP already tests binary safety (embedded NUL, fragmented reads), so the
transport does not need a separate binary mode.

## Datatype decisions needed from the dialect owner

| Value | Proposed representation | Open question |
|---|---|---|
| NULL | `none` | confirmed |
| integer | native integer | range ±2^59 |
| 64-bit integer | two 32-bit halves or decimal string | dialect choice |
| DECIMAL/NUMERIC/INT128 | decimal string | exact scale; no float |
| text | `STRING!` UTF-8 bytes | CHAR padding policy |
| bytes/blob | `STRING!` bytes or blob handle | size/stream policy |
| boolean | integer 0/1 | dialect tag or native boolean? |
| date/time/timestamp | ISO-8601 string | time-zone variants |
| UUID | 16 bytes or hex | dialect choice |
| array | block | later phase |

The Firebird adapter must bind values server-side; no client-side SQL
escaping. Firebird 5 accepts only positional `?`; if the dialect reuses a
parameter slot, the adapter must duplicate the value at the wire position or
the dialect must guarantee one `?` per slot occurrence.

## Transaction lease

TCP has no transaction concept. The Firebird driver will lease a connection
and expose begin/commit/rollback; the dialect owner must confirm whether the
adapter receives a lease or a transaction handle. One connection may have one
active operation at a time; multiple connections are independent.

## Questions

1. Is the byte representation above acceptable, or does the dialect define
   typed values already?
2. How should a 64-bit integer be represented (`[ 'int64 high low ]` vs decimal
   string)?
3. Does the dialect reuse parameter slots? If yes, duplicate or rewrite?
4. What is the exact adapter/lease shape for transactions?
5. Should `bin` be a shared dialect library or a driver dependency?

Until these are answered, TCP remains a transport-only module and makes no
dialect-compatibility claim.
