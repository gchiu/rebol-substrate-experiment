# GL-SRS9-FAILURE-CONTAINMENT-01

Date: 2026-12-10
Candidate: accounts staging only (isolated port 9458 for tests)
Status: **implementation and isolated containment tests complete; not deployed to 9456**
Independent acceptance baseline: **`66ebe33e`** (`design/gpk-2-acct-r`)

## Correction to the earlier record

Section D of the earlier draft of this report is **withdrawn** insofar as it
asked for an explanation of allegedly unreported implementation crashes. The
corrected attribution is:

| Period | Runtime | Unplanned exits | `** halted` | Cause |
|---|---|---:|---:|---|
| 8 Dec 05:54–06:06 | pre-`0c7f0efe` | 6 | 0 | Claude's SRS4 acceptance test |
| 8 Dec 08:18–08:21 | `0c7f0efe` | 27 | 21 | Claude's SRS5 hostile testing |
| 9 Dec 21:33 – 10 Dec 08:15 | `a4133ff6` | 0 | 0 | no crash |
| 10 Dec 08:15 / 09:07 | `a4133ff6 -O2` | 2 | 2 | Claude's SRS8 oversized-history probes |

The two `sqlite/reply` halts on 10 December are the P1 reproducer and its
resync. **No crash occurred during DeepSeek's SRS8 implementation work.** The
general requirement to report unexpected service terminations and inspect the
service logs remains in force.

The oversized-response runtime defect and legacy event duplication remain
valid release blockers. SRS9 contains the known trigger and fixes the
duplication; it does not change the runtime, so the runtime defect is still
open for any other oversized reply.

## P1 — oversized history containment

### Server bound

`app/save-history-sql` now refuses a union whose stored state plus the incoming
state exceeds **14,336 bytes**. The check is conservative and retry-safe:

- a client chunk is at most 7,000 bytes, so an idempotent retry of a full
  chunk (7,000 + 7,000) still fits;
- a third batch cannot grow a row indefinitely: the stored row stops at
  roughly 14 KB;
- a legacy row already over the bound cannot accept any further events.

A failed history save returns 409, which the existing client conflict path
handles by fetching and retrying. Legitimate SRS9 clients never reach the bound
because their chunks are bounded and legacy events are content-addressed.

### Sync cannot read an oversized history row

All sync queries now exclude `__srs_h_*` rows whose `state_json` is over
14,336 bytes:

- `app/sync-sql` (full history);
- `app/sync-sql-auto-1` (automatic history, also size-bounded).

Materialised `__srs_*` item rows are unchanged and still restore. The
quarantined `s8pgrow` row (63,624 bytes) is therefore skipped rather than sent
to the runtime. Its history is **not deleted**.

The 60,000-byte response budget and the single-row skip in `app/sync-row`
remain as a second boundary.

### Repair tool

`tests/srs9/repair_history.py` splits an oversized row into the same bounded
rows the client uses (40 events / 7,000 bytes per chunk, content-addressed
buckets, one row per id-less occurrence). It is offline, refuses to write
without a backup, and verifies the event count before deleting the original.

Dry run and apply on a **copy** of the evidence database:

```text
oversized rows: 1
{"student": 161, "lesson": "__srs_h_0123456789abcdef_0", "bytes": 63624,
 "events": 400, "new_rows": 190, "new_events": 400, "preserved": true}
rows 190 events 400 max bytes 1137
old row present False
```

The evidence database and the live `s8pgrow` row were not modified.

## P2 — legacy event ownership

`cloud.js` now separates:

- **SRS8 events** (`ev-learner-<profile>-…`): owned by that device, uploaded to
  its device chunk rows as before;
- **legacy events** (pre-SRS8 `ev-<uuid>`): grouped by a content-addressed hash
  of the item key and event id, so every device computes the same small set of
  rows instead of one copy per device;
- **id-less events**: one row per occurrence, keyed by a hash of the event JSON
  and the occurrence number, so the server's `UNION` cannot collapse identical
  repeats.

The server's existing history union remains idempotent for these rows. A
duplicate upload of the same bucket produced **5 events, 5 unique ids** in the
isolated test.

## Isolated verification

Environment: runtime `a4133ff6-o2`, a copy of the pre-quarantine evidence
database, app on `https://127.0.0.1:9458`, no change to 9456.

| Check | Result |
|---|---|
| App parse and startup | PASS (67,237 bytes; the SRS8 source was at the code capacity, so the SRS9 app adds no new functions, only the bound/sync predicates and client logic) |
| Login and sync with the 63,624-byte row present | PASS: HTTP 200, only the 41-byte materialised row returned, service alive |
| Save a new event into the 63,624-byte row | PASS: 409, row unchanged, service alive |
| Grow one row through the union | 10,164 bytes stored after two 5,094-byte batches; third batch 409; row stayed 10,164 bytes; service alive |
| Legacy row computation on two synthetic devices | PASS: identical bucket row ids for the same legacy event set |
| Id-less repeats | PASS: two identical events produced two occurrence rows |
| Duplicate bucket upload | PASS: 5 events, 5 unique ids |
| Repair tool on a database copy | PASS: 400/400 events preserved, max row 1,137 bytes |

The immutable suites were **not modified**:

- `tests/independent/glon-languages-acceptance/srs7/run_all.sh`
- `tests/independent/glon-languages-acceptance/srs8/run_srs8.sh`

They must be rerun unmodified at baseline `66ebe33e` before any pilot.

## Remaining limitations and blockers

- **Runtime defect remains.** A `sqlite/reply` field near 64 KB still halts the
  whole service. SRS9 prevents the known history trigger; it is not a runtime
  fix.
- **Oversized rows remain in place.** `s8pgrow` is quarantined; its evidence is
  preserved. Other oversized legacy rows are skipped by sync and can be split
  with the repair tool after a backup.
- The repair tool produces many small rows (400 events → 190 rows), which is
  bounded but increases row count and sync pages.
- The 409-on-bound response is indistinguishable from a stale-version conflict
  at the HTTP level. Legitimate clients do not reach it; a hostile client can
  cause repeated conflict retries for its own row.
- The SRS9 candidate has not been deployed to 9456 and has not had the full
  independent suite run.
- The runtime, canonical S1, scheduler policy and account schema are unchanged.

## Files

```text
integrations/glon-languages-card-lessons/patches/gl-srs9-app.patch
integrations/glon-languages-card-lessons/patches/gl-srs9-cloud.js.patch
tests/srs9/repair_history.py
docs/design/GL-SRS9-FAILURE-CONTAINMENT-01.md
```
