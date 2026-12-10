# GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-01

Date: 2026-12-10
Branch: `fix/runtime-http-failure-containment`
Worktree: `/var/tmp/glon-runtime-http-containment`
Implementation commit: `699961c`
Base: `7979586` (canonical runtime + accounts app)
Status: **fixed and verified in isolation; not merged into the canonical runtime**

## 1. Root cause

The halt is not a SQLite error and not an HTTP error. It is the managed
allocator failing inside `sqlite/reply`.

Path:

1. `sqlite/step` returns a row. `encode_row()` in `glon_sqlite.c` serialises
   the row into `result->data` (up to the 64 KiB `GLON_SQLITE_MAX_ROW`).
2. `run_sqlite_reply_native()` builds `[ sqlite/reply id 'row reduce [ mk-string
   [byte ...] ] mk-string [ ] ]` with the host value builder.
3. `mk-string` in `glon-lib/prelude.glon` calls `alloc` for a single managed
   `STRING!` of the field length (one cell per byte).
4. The collector is non-moving. A large single allocation needs a contiguous
   free extent. If no such extent exists after a collection, `emit_alloc` takes
   the genuine-OOM branch:

   ```asm
   asm_host(HOST_DUMP); asm_halt();
   ```

   There is no SIN! and no callback. The host prints
   `sqlite/reply: ** halted (no SIN!: a machine-level fail-stop)` and the
   service exits.

This explains the observations in the SRS8 acceptance report:

- 57,984 bytes succeeded; 63,624 bytes halted. The difference is the largest
  available contiguous extent after collection, not total free cells.
- The full accounts app fragments the non-moving heap across a long session;
  a minimal app with an empty heap can still allocate 63 KiB.
- The halt repeats on every sync that reads the poisoned row, because the same
  allocation is attempted again.
- The failure is in `sqlite/reply`, the same point as the 21 SRS5 halts.

## 2. Minimal application-independent reproducer

`tests/runtime-http-containment/oversize8k.glon` uses only SQLite and the loop
library. It creates an 8,192-byte text row, selects it 50 times, then selects a
small row. Built with `MEM_PROFILE=constrained` (7,232 managed cells):

Baseline binary (`18820f2c…`, 305,544 bytes):

```text
[dump] IP=4179 SP=16381 RP=24562 HP=35504 top=35494
glon: sqlite/reply: ** halted (no SIN!: a machine-level fail-stop)
glon: sec/sqlite: sqlite/reply callback failed (status 4)
exit 1
```

No application, HTTP, account or lesson code is involved.

## 3. Fix

`glon_sqlite.h` adds `GLON_SQLITE_REPLY_MAX` (16,384 bytes).
`glon_sqlite.c:encode_row()` computes:

```c
size_t heap = (size_t)(R0S1_HEAP_LIMIT - R0S1_HEAP_BASE);
size_t reply_cap = heap / 2;
if (reply_cap > GLON_SQLITE_REPLY_MAX) reply_cap = GLON_SQLITE_REPLY_MAX;
size_t limit = cfg->max_row < reply_cap ? cfg->max_row : reply_cap;
```

Every output-size check uses `limit`, so an oversized row is rejected with
`GLON_SQLITE_TOO_LARGE` **before** the host value builder attempts the large
`STRING!`. The failure travels through the ordinary `sqlite/reply` failure
callback as `SIN!` `sqlite` `too-large`; the request fails, the service does not.

The cap is policy, not a new allocator: it reserves at least half of the
managed heap for everything else and keeps one reply well below the observed
failure size. It is profile-aware:

| Profile | Managed capacity | Reply cap |
|---|---:|---:|
| constrained | 7,232 cells | 3,616 bytes |
| server | 540,000 cells | 16,384 bytes |

The SRS9 application bound is 14,336 bytes per history row, below the server
cap, so SRS9's legitimate rows still fit.

The change is in `glon_sqlite.c`/`.h` only. Frozen S1 is untouched; the
canonical runtime is not changed on this branch.

## 4. Request-level evidence

### Minimal reproducer (constrained)

Fixed binary (`e11e7c69…`, 305,616 bytes):

```text
STEP-ERR    (50 times)
ok
DONE
exit 0
```

The 8,192-byte row is rejected 50 times; the following small query succeeds in
the same process.

### HTTP availability (server profile)

`tests/runtime-http-containment/httpserver.glon` serves `/big` (63,624-byte row)
and `/ok`. With the fixed server binary (`bf95cdbf…`, 529,336 bytes):

```text
50 × 500
/ok → 200
process alive
```

No `** halted`, no service drain failure, no restart. The oversized route
returns `500 too-large`; the normal route still succeeds afterwards.

### Regression checks

- 50 consecutive oversized SQLite selects, then a normal select: pass.
- 50 consecutive oversized HTTP requests, then a normal request: pass.
- Baseline constrained binary: fails at the first oversized select with
  `sqlite/reply` halt, as expected.
- `./check-frozen-s1.sh`: `OK: S1 substrate frozen at f90496c…; all frozen
  files unchanged.`

## 5. SRS9 integration

### Bounded segmentation, not permanent rejection

The SRS9 client builds history rows at 40 events **and 7,000 bytes**, rotating
to a new row id (`_<device>_<chunk>`) when either bound is reached. A profile
with 150 production events produced:

| Measure | Result |
|---|---:|
| Rows | 4 |
| Largest row | 5,484 bytes |
| Smallest row | 4,134 bytes |
| Events covered | 150 |
| Unique ids | 150 |

No row approaches the 14,336-byte server bound or the 16,384-byte reply cap, so
saves are segmented and accepted rather than rejected. The 7,000-byte chunk is
the automatic segmentation point; the repair tool is the recovery path for
rows created by older clients.

### Oversized historical rows

`tests/srs9/repair_history.py` splits oversized rows into the same bounded
buckets, verifies the event count, requires a backup, and only then removes the
original. On a copy of the evidence database:

```text
oversized rows: 1
{"student": 161, "lesson": "__srs_h_0123456789abcdef_0", "bytes": 63624,
 "events": 400, "new_rows": 190, "new_events": 400, "preserved": true}
rows 190 events 400 max bytes 1137
old row present False
```

Every accepted event is preserved; nothing is silently omitted. The live
`s8pgrow` row and evidence database were not modified.

## 6. Runtime identities

| Item | Value |
|---|---|
| Branch | `fix/runtime-http-failure-containment` |
| Implementation commit | `699961c` |
| Base commit | `7979586` |
| Fixed constrained binary | `e11e7c69475352e4a0acba957d1f55f0d62301cfc88117b2930ff30a361e1310`, 305,616 bytes |
| Fixed server binary (HTTP test) | `bf95cdbf21b70fe70a28975cb6773b86f7dc53fad254447ea2e9c441eee583f2`, 529,336 bytes |
| Fixed server rebuild | `d726e78c64eeb0b049e06d708fd7af7c642850c08c74e0c9eacf15c1c50dcb00` (CivetWeb embeds `__DATE__`; the date differs between rebuilds) |
| Baseline constrained binary | `18820f2c524bdf1d0bec4e136a166536788a8d8ea73192535668655f206c2e57`, 305,544 bytes |
| Profiles | `constrained` (reproducer), `server` (HTTP) |
| Frozen S1 | `f90496c26dc45c7a387d8fc8639cd2781507d3d2`, unchanged |

## 7. Remaining limitations

- The allocator itself still fail-stops on a genuine OOM; this fix prevents the
  known SQLite reply path from reaching it, not every possible allocation.
- The reply cap is a fixed policy. A legitimate row larger than the cap must be
  paginated or chunked by the application; it cannot be returned as one value.
- The baseline server profile can return a 63 KiB row when the heap is empty;
  the halt depends on fragmentation, so the constrained reproducer is the
  deterministic regression, not the server reproducer.
- The branch has not been merged into the canonical runtime and has not had
  independent acceptance. The SRS9 app remains on its own application-level
  containment commit `eaca49f`.
- The HTTP test used a minimal app on port 9460; no accounts or learner data
  were involved.

## 8. Files

```text
glon_sqlite.c
glon_sqlite.h
tests/runtime-http-containment/oversize8k.glon
tests/runtime-http-containment/httpserver.glon
tests/runtime-http-containment/README.md
docs/design/GL-RUNTIME-HTTP-FAILURE-CONTAINMENT-01.md
```
