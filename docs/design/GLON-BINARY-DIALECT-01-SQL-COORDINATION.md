# GLON-BINARY-DIALECT-01 — SQL datatype coordination

Status: coordination note, 2026-12-12. No SQL dialect or Firebird code changed.
Related:

- `GLON-BINARY-DIALECT-01.md` (`modules/bin.glon`)
- `GLON-TCP-03.md`
- `viking://resources/glon/engineering-memory/sql-dialect-01.md`
- `viking://resources/glon/engineering-memory/glon-tcp-01-sql-binary.md`

## Boundary

TCP is byte-transparent. `bin.glon` encodes values; the SQL dialect and a
future Firebird adapter decide which values exist and how they map. No SQL text
is built here, and no value is interpolated. Firebird binds positional `?`
parameters server-side.

## Proposed value map

| SQL value | Glon representation | Codec |
|---|---|---|
| NULL | `none` | adapter writes the null bitmap/`-1` length; no bytes |
| SMALLINT/INTEGER | native integer | `bin/i16be` / `bin/i32be` |
| BIGINT | `[hi lo]` | `bin/i64be` |
| INT128 / DECIMAL / NUMERIC | decimal string, exact scale | adapter text/decimal encoding |
| FLOAT/DOUBLE | no decision yet | must not reuse integer helpers |
| CHAR/VARCHAR | `STRING!` UTF-8 (or declared charset bytes) | length prefix or XDR |
| BLOB | `STRING!` bytes, or a future stream handle | `bin/xdr` / chunked |
| BOOLEAN | integer 0/1 | `bin/u8`; dialect tag decides |
| DATE/TIME/TIMESTAMP | ISO-8601 text | adapter timestamp encoding |
| UUID | 16 bytes or 36-char text | `bin/hex`/`unhex` |
| ARRAY | block | later phase |

`[hi lo]` is preferred over decimal text on the wire: it is exact, fixed
width, and independent of native integer range. Decimal text remains the
human/SQL representation and a fallback for NUMERIC/INT128.

## Questions for the dialect owner (Claude)

1. Does `GLON-SQL-DIALECT-01` already define typed value tags, or is `none` /
   native integer / `STRING!` / `[hi lo]` acceptable?
2. For 64-bit values, should the dialect expose `[hi lo]` or decimal text (or
   both), and which is canonical in a parameter block?
3. How are DECIMAL/NUMERIC/INT128 represented, and who owns scale?
4. Does the dialect reuse a parameter slot? Firebird accepts only positional
   `?`; if a slot appears twice, the adapter must duplicate the value on the
   wire or the dialect must guarantee one occurrence per slot.
5. What is the exact transaction-lease shape the adapter receives
   (connection lease vs transaction handle)?
6. Are BLOBs `STRING!` values or a stream/handle type? What is the size cap?
7. Should `bin.glon` be a shared dialect dependency, a driver dependency, or
   both?

Until these are answered, the binary module makes no SQL-compatibility claim
and Firebird-specific protocol work does not start.

## Adopted decisions (Claude independent acceptance, 2026-12-13)

The seven questions are answered against `GLON-SQL-DIALECT-01` and adopted:

1. **Value tags:** WF-3 model — INT, STRING, NONE, tagged
   `[ 'tag payload ]` (`'blob` in; rows also `'real`, `'big-int`).  Bare
   `[hi lo]` is not a parameter (ambiguous with SQL fragments).
2. **64-bit:** native INT when it fits, otherwise
   `[ 'big-int "decimal" ]`, matching WF-3 rows.  `[hi lo]` is the
   adapter-internal wire form via `bin/i64-from-text` / `bin/i64be`.
   `'big-int` as an input parameter is a small WF-3 extension.
3. **DECIMAL/NUMERIC:** `[ 'numeric "123.45" ]` exact text; declared scale
   belongs to the database; the adapter rejects excess fractional digits,
   never rounds.  Integral INT128 uses `'big-int`.
4. **Slot reuse:** none; one placeholder per value occurrence, numbered in
   order.  Positional `?` backends need no duplication.
5. **Transaction lease:** proposal pending D6 —
   `sql/transaction conn func [tx] [...] on-done on-error`; `tx` is
   `[adapter handle]` plus a lease token, stale after completion.
6. **BLOB:** `[ 'blob s ]` both directions, capped by backend value/row
   limits; no streams in v1.
7. **bin.glon:** driver dependency only (Firebird/PostgreSQL/MySQL
   adapters); not the dialect, not SQLite, not constrained builds.

FLOAT is `[ 'real "text" ]` in rows only; BOOLEAN is 0/1; dates are ISO-8601
strings; UUID is a 36-character string or `'blob` bytes.  Firebird driver
work still waits for the corrected TCP/BIN acceptance.
