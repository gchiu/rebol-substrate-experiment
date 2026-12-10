# GL-SRS8-PERSISTENCE-ARCHITECTURE-01

Date: 2026-12-10
Build: `20261210-srs8-06`
Implementation commits: `863c7da`, `33a9f63`, `728b32f`, `0e189d2`, `1893eb5`
Asset build commit: `bd06a29`
Docs commit: `767f25f`
Candidate: accounts staging 9456 only
Production readiness: **not declared**. Claude must rerun the independent suite.

The independent suite is committed at baseline `4d752d41d5644ea88c4da154319e3bdc34edf150`
on `design/gpk-2-acct-r`. It was reviewed in an isolated worktree and was **not
modified**. The SRS7 report was also read from OpenViking. This report combines
the report's blockers B1/B2/B3 and L1–L9, the immutable suite runs below, and
the implementation regression suite in `tests/srs8/`.

## 1. Authoritative client state

### Ownership

| Layer | Owns | Mutates | Persists |
|---|---|---|---|
| `learner.js` | Profile schema, item states, history, event ids, scheduler version | `review`, migrations, `mergeHistory` | `localStorage` `glon-l3-profiles-v1` |
| `app.js` | In-memory view (`profiles`, `current`), UI and lesson iframe bridge | grades and lesson progress through `current`, then `save()` | only through `Learner.saveProfiles` |
| `cloud.js` | Network, per-row change generations, pending/quarantine queues, merge | the latest profile loaded from `localStorage`, never a stale app copy | pending/versions/quarantine keys, profiles |
| server | Accepted rows, monotonic lesson columns, event union | SQL UPSERT | SQLite |

B1's cause was that `app.js` held a `profiles` array and `current` object
across an await in `cloud.js`; cloud merged remote events into a *different*
object loaded from storage, then the next app grade saved the stale array back.

The fix is an explicit state-change boundary:

- `Learner.notifyStateChanged()` dispatches `glon-state-changed`.
- `cloud.js` dispatches it after every merge/remote application and on logout.
- `app.js` listens before `Cloud.start()`, reloads the profile list from
  storage, re-binds `current` by id (or active id), and re-renders. The grade
  handler reads the refreshed global `current`, so later grades mutate the
  merged object.
- `cloud.fetchAndMerge` re-reads the profile **after** the network await and
  applies/merges synchronously, so a local grade made during the await is
  included rather than overwritten by a stale object.

`tests/srs8/state_refresh.js` confirms the second context's
`current.items` contains the first context's accepted item after a pull.

### Server-enforced preservation

The client is no longer trusted to preserve history:

- A `__srs_h_*` history save is a SQL UPSERT whose `state_json.history` is the
  **union** of the old and incoming event arrays, deduplicated by identical
  JSON through `json_group_array(json(value))`.
- A `__srs_*` materialised item save uses `json_patch`, so a stale object that
  omits item keys cannot delete them.
- Lesson columns remain monotonic: `started`/`completed` are OR-ed and
  `last_slide` is `MAX`.
- Event ids remain the idempotency key. The client's `mergeHistory` keeps one
  copy per id and preserves legacy id-less events as a multiset.

`tests/srs8/server_merge.py` sends `e1`, `e2`, then a stale save containing only
`e1`; the server returns `e1,e2` once each. A base save with item A followed by
a stale save with item B keeps both A and B.

### Mutation/acknowledgement semantics

- A local grade mutates the active profile and immediately calls
  `Learner.saveProfiles`.
- `queueChanges` compares the new snapshot with `previous`; changed row keys go
  to the per-student pending set and get a new **generation**.
- `flush` captures the generation and the serialized state it sends. A 200
  deletes the key only if the generation is unchanged; otherwise the newer
  state remains pending and triggers an immediate follow-up upload.
- `previous` is updated from the state actually acknowledged, never from a
  newer local copy.
- Server version conflict (409) fetches, merges and retries without reloading
  the page.
- Permanent 400/413 rows are moved to `glon-cloud-quarantine-v1` so they cannot
  block later rows; the status says a rejected save was quarantined.
- The status is `Syncing…` during a flush, `Synced.` only when the queue is
  empty, and pending/quarantine text otherwise.

## 2. Scheduler exhaustion (B2)

### Root cause

Not Glon language semantics, not the scheduler policy and not the JS binding.
`glon_run` in the standalone WASM runtime parses a fresh program on every call.
Parsed cells and interned spellings come from `malloc`, a bump allocator over a
**persistent 64 KiB heap** that is not reset between primer runs (only the
separate host-argument arena is). At call **4,083** the heap is exhausted and
the machine fail-stops with no `SIN!`.

`tests/srs8/scheduler_limit.js` reproduces this with no learner code:

```json
{"callsAttempted":4083,"failedAt":4083,
 "lastResult":"** halted (no SIN!: a machine-level fail-stop)"}
```

This is recorded as the separate runtime issue
`docs/design/GL-RUNTIME-RUN-HEAP-EXHAUSTION.md`, with a proposed transient
parse arena / mark-restore fix. The canonical runtime was **not** changed.

### Mitigation

`student/scheduler.js` caches the WASM module, library text and scheduler text,
and re-instantiates the pure scheduler every 3,000 calls. This is not a page
reload, does not change the policy and is bounded. 100,000 calls pass:

```text
calls 100000, 34 boots, 117.9 s, RSS 74,883,072 B, heap 4,953,256 B
```

The application no longer replays the whole history on every merge:

- a fresh restore trusts materialised item rows and does not replay events;
- a returning device replays only items whose event union gained new events,
  and only when its profile is scheduler version 2;
- a scheduler failure in the grade handler leaves the card on screen and shows
  `Grade not saved`, so the grade is never silently dropped.

## 3. Bounded incremental persistence

### What was evaluated

A normalised `review_events` table plus a separate materialised-state table was
evaluated. It would require a schema migration and would diverge from the
existing `__srs_*` rows used by the SRS6/SRS7 acceptance seeders. The existing
rows already have the right shape: `__srs_h_*` is an event log with stable ids,
and `__srs_*` is materialised scheduler state.

The SRS8 decision is therefore to make that log **append-only, bounded and
incremental** rather than to introduce a new schema:

- Each history chunk is limited to 40 events **and 7,000 UTF-8 bytes** of
  serialized event JSON. Chunk ids also include a stable per-browser device id, and each chunk
  contains only events originating from that profile, so different devices
  append separate rows without duplicating other devices' events and one row
  cannot grow without bound. A long item key can no longer create an 8 KB+ row.
- Server history writes union old and new events; a stale client cannot delete
  an accepted event.
- The client uploads only changed rows (per-row generations), so a new grade
  does not retransmit the whole account.
- A 400/413 row is quarantined, not retried forever, so it cannot block later
  rows (no head-of-line blocking).
- All historical events stay on the server. Restoration does not need them:
  `__srs_*` rows are the materialised state.

Test evidence: a 102-event item with a 70+ byte key produced 9 rows, largest
6,894 bytes, zero 413s and pending 0.

### Restore behaviour

`/api/sync` accepts `history=0`, `history=1` and `history=auto`, and returns up
to 200 rows per page with a 60 KiB response cap (the runtime response buffer is
64 KiB). On a fresh device `cloud.js` asks for `history=auto`: the server
also includes history rows only when the account has at most 20 history rows,
so small accounts restore their event ids for the independent ledger while
mature accounts skip the history transfer. A device that already has local
history asks for full history so merges remain complete.

### Batch/repair rules

- Chunks are the batches; each row is accepted atomically by the SQL UPSERT.
- Event ids make retries idempotent.
- A stale row merge is a union, not an overwrite.
- A permanently invalid row is quarantined and reported; it can be exported
  from `glon-cloud-quarantine-v1` for repair.
- No schema migration is required. A future normalised event table remains a
  documented option if event volume or cross-course queries justify it.

## 4. Scheduler versioning

- Scheduler policy version: **2** (`Scheduler.version`, `Learner.SCHEDULER_VERSION`).
- New profiles store `prefs.schedulerVersion = 2`; a review also stamps the
  profile.
- Maximum interval: **3,650 days** (ten years), enforced in `scheduler.glon` in
  addition to the due-date cap. 100 consecutive Good or Hard grades end at
  3,650, not overflow/negative.
- Old profiles are not replay-rescheduled on upgrade: automatic event replay
  only runs for profiles at version 2, and existing materialised states are
  kept until the next review. A scheduler upgrade should bump the version and
  either keep old materialised states or replay with a versioned policy.
- Immutable history remains the source of truth; derived state can be rebuilt
  by `Learner.rebuildItemStates` with the current policy when explicitly
  required. Test/migration code must record the policy version it used.

## 5. Authentication and operations

### 256-byte login cap: rejected

Worst legitimate supported form: 64-byte username + 128-byte password, every
byte percent-encoded:

```text
username= (9) + 64*3 (192) + & (1) + password= (9) + 128*3 (384) = 595 bytes
```

A 256-byte cap rejects this valid login. The candidate uses **640 bytes** before
form decoding: the 595-byte valid login returns 200, while a 1 KiB attack body
is rejected with 413 before percent-decoding. This is the measured smallest
round cap above the legitimate worst case, not 256. The save limit remains 8,192
bytes and the runtime/Caddy limits remain 12,288 / 12KB.

### Per-client authentication rate limit

Caddy v2.11.9 in this environment has no rate-limit module. The application adds
a per-client **failed-authentication** limit in the existing `login_rate` table:
30 failures in 300 s per `X-Forwarded-For` address, returning 429. It is
incremented only for wrong credentials/unknown users, not for malformed or
oversized bodies, so validation and login canaries are not blocked. Local test:
30 × 401 then 429; a different IP still gets 200. This is a pilot-grade
control; a Caddy rate-limit plugin or a dedicated edge limiter should replace
it in production.

### TLS

Staging uses Caddy's internal certificate at the IP address. Production/pilot
needs a DNS name and standard ACME:

```caddyfile
https://pilot.example.org {
    tls admin@example.org
    ...
}
```

Caddy obtains and renews the certificate through ACME; ports 80/443 must be
reachable. No new external dependency is introduced. The existing internal
certificate is unsuitable for public trust and is explicitly a staging
limitation.

## 6. Restore benchmarks

Seeded accounts, 100 items, 1,000–50,000 review events, 1.5 s artificial
latency on every `/api/sync`, fresh browser, `history=0`:

| Events | Time | sync requests | bytes | JS heap |
|---:|---:|---:|---:|---:|
| 1,000 | 4.225 s | 1 | 44,051 | ~10 MB |
| 5,000 | 4.548 s | 1 | 44,051 | ~10 MB |
| 10,000 | 4.362 s | 1 | 44,051 | ~10 MB |
| 50,000 | 4.232 s | 1 | 44,051 | ~10 MB |

The history length no longer contributes to first restore. A device with local
history still fetches history for merge; that path is the remaining
history-proportional case and is documented below.

## 7. Regression evidence

- Scheduler raw limit: 4,083 fail-stop, reproduced.
- Scheduler 100,000 calls: PASS, 34 boots.
- Scheduler version/cap: 3,650 days, version 2.
- B1 state refresh: remote item visible in `current`; app listener bound.
- Server merge: stale history cannot delete `e1/e2`; base `json_patch` keeps A+B.
- 72+ byte key, 102 events: 9 rows, max 6,894 bytes, no 413.
- Two-device race/retry: 27/27 unique events, 0 duplicates, 6 Again.
- Three devices: 3 shared + 9 distinct = 12/12 unique; all `Synced.`
- Lesson completion during its own upload: `completed=1`, slide 20.
- Same-row completion conflict: `completed=1`, slide 20 (monotonic UPSERT).
- Page close + server restart: pending restored, one event, one unique.
- Account switch A → B → A: B sees 0 A events; A pending restored.
- 1,000 error requests: 500 × 409 + 500 × 401; login after 200.
- Longest login 595 bytes: 200; 256 cap would reject.
- IP failure limit: 30 × 401 then 429; other IP 200.
- SRS7 suite: `browser_race`, `lesson_conflict`, `account_switch`,
  `server_regression` pass.
- SRS6 JSDOM: `LEARNER_TESTS_PASS`, `CLOUD_RESTORE_TESTS_PASS`.

### Immutable independent suite (baseline 4d752d4)

| Scenario | Result |
|---|---|
| `sync.py stale` | PASS: 20/20 events, 0 lost, 0 duplicate, 5 Again, completion kept |
| `sync.py three` | PASS: 75/75, 3 devices, 0 duplicate; fresh restore 75/75 ids |
| `sync.py lostack` | PASS: 17/17, 6 lost acks, 0 duplicate, no probe violation |
| `sync.py legacy` | PASS: 15/15, 3 id-less events, 2 identical repeats kept, restore 3 null ids |
| `sync.py slide` | PASS: server and new device keep furthest slide 9 |
| `sync.py clocks` | PASS: 30/30; future-dated events preserved; two restores identical |
| `sync.py offline` | PASS: 55/55, 40 offline + 15 online, no loss/duplicates; status never Synced while pending |
| `load.py errorpath` | PASS: 1,000 requests, 0 5xx, canaries 20/20 |
| `isolation.py` | PASS: 38/38 |
| `authburst.py` | PASS availability: 0 legit failures; 1 KiB attacks all 413; 24 attackers legit p50 0.20 s, max 0.32 s |
| `growth.py 2,000` | PASS: 2,000 events, 149 rows, max row 6,903 B, scheduler failures 0, working after restore |
| `growth.py 5,000` | PASS: 5,000 events, 225 rows, max row 7,011 B, scheduler failures 0, working after restore |
| `oversize_row.py` | PASS: 40-event long-key row, 15 grades, pending 0, status Synced, no 413 |

The full `run_all.sh` was started but interrupted by a host restart during the
concurrent-student phase; the scenario stages above were then run individually.
No suite assertion or workload was changed.

Existing data: the pre-SRS8 backup has 77 students / 3,444 lesson rows; the
live database after tests has 83 students / 3,489 rows, **0 removed**. The five
changed pre-existing rows belong only to disposable `s7stage`; no non-test
account row changed.

## 8. Identities and deployment

| Item | Value |
|---|---|
| Build | `20261210-srs8-06` |
| Runtime | `glon-runtime-a4133ff6-o2/glon`, SHA-256 `7010e32e60ada6583e264c54f7135156e4816890e08d842957fb31663099fa0e` |
| `modules/web.glon` | `d9437ad362e2f82a6d87d9fa93838bc5ebb23b9e1319dfb566400526e145f54b` |
| `app9457.glon` | `2d5224763c0f5c0c43f6f0cfcc080b957e2bf520f334ab11b7325f2ef898d2c9` |
| `cloud.js` | `5b7ca5149e025033879da8c31e978c1b57252442da2734ec4d89089135756501` |
| `learner.js` | `b768e02394bd1309cd70c76e5e7dfeb49e941ea8fd5cd50303198a8cf7e27333` |
| `app.js` | `d186ccf9223af33a5283770819361263ab32a5f7fce341f9cd0806baae465214` |
| `scheduler.js` | `c13fb2863876843d8f271c4a98c70b23406c3dd6b8307e5b920d2f274b8bc9d0` |
| `scheduler.glon` | `81e9a6232611df97fca581d59f56883ce2d1292a0283486e863ccc0c27e46ec0` |
| Caddyfile | `e40da85e2d44c297d7831da20a103abeb007ae1de2ab09d5d0e72a09e99042a7` |
| Runtime flags | `--http-max-body 12288` |
| Caddy body limit | `12KB` |
| Access log | filtered `Cookie`, `Authorization`, `X-CSRF-Token`, `Set-Cookie` |

## 9. Migration, backup and rollback

**No schema migration.** The tables and `__srs_*` rows are unchanged. New client
fields are `prefs.schedulerVersion`, pending-per-student keys, version keys and
the quarantine list in `localStorage`.

Pre-SRS8 database backup:

```text
/var/tmp/glon-card-accounts-stage/backups/accounts-pre-srs8-deploy-20261210T025614Z.db
```

Rollback to the SRS7 candidate (database untouched):

```text
/var/tmp/glon-card-accounts-stage/rollback-srs8.sh
```

It restores the SRS7 app and web files from
`/var/tmp/glon-srs8-build/srs7-rollback/`, the SRS7 deploy metadata and the
unchanged Caddyfile, then restarts the runtime. The SRS6 rollback script remains
available as the deeper fallback.

## 10. Remaining limitations

- The existing row log is append-only only by server enforcement; it is not a
  normalised event table. A stale base item row can still overwrite item
  scheduling state (events remain safe).
- A returning device with local history fetches all history for merge; only the
  first restore is history-independent.
- Replay of dirty items can still process many events; the scheduler wrapper
  recycles but the work is proportional to those items' histories.
- The 30/300 s per-IP limit is application-level and only counts failed
  credentials; Caddy has no rate-limit module here. A dedicated edge limiter is
  still required for a public pilot.
- The staging TLS certificate is internal. Real ACME needs a DNS name and open
  80/443.
- Scheduler policy v2 caps intervals at 3,650 days; old materialised states are
  not rescheduled until the next review.
- Quarantined rows are retained locally and surfaced, but there is no automatic
  repair UI.
- The independent acceptance suite could not be reviewed from this environment;
  Claude's rerun remains authoritative.
- This candidate is staging-only and not declared production-ready.

## 11. Files

```text
integrations/glon-languages-card-lessons/patches/
  gl-srs8-cloud.js.patch
  gl-srs8-learner.js.patch
  gl-srs8-app.patch
  gl-srs8-scheduler.js.patch
  gl-srs8-scheduler.glon.patch
  gl-srs8-version.patch

tests/srs8/
  scheduler_limit.js
  scheduler_100k.js
  scheduler_version.js
  state_refresh.js
  three_devices.js
  server_merge.py
  seed_events.py
  restore_bench.js
  login_limits.py
  README.md

docs/design/GL-RUNTIME-RUN-HEAP-EXHAUSTION.md
```
