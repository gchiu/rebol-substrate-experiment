# GL-SRS7-SYNC-INTEGRITY-01 — reliable student persistence

Date: 2026-12-10
Task: GL-SRS7-SYNC-INTEGRITY-01
Build: `20261210-srs7`
Implementation commits: `e8d509e` (sync base), `86e31d3` (completion race
test), `ff7be5f` (account isolation + monotonic lesson UPSERT), `c27c8af`
(Caddy header filter). Final docs: `80915f2`. Deployment metadata: `1c29344`.
Candidate: accounts staging only, `https://160.30.240.168:9456`
Production readiness: **not declared**. Claude's independent acceptance test
must rerun against this candidate.

## 1. Root causes

### 1.1 Silent loss of changes made during an upload

`cloud.js flush()` took a snapshot of the pending keys, uploaded each row from a
profile loaded before the loop, and then unconditionally called
`pending.delete(key)`. A save made while that row's `PUT` was in flight added
the same key back to `pending` and updated `previous`, but the upload's success
path deleted it. The new signature was already in `previous`, so no later
`queueChanges` detected it. The UI reached an empty pending set and printed
`Synced.`. The acceptance run measured 14 of 571 review events and 8 of 26
lesson completions lost this way.

### 1.2 Cross-device overwrite

Every `409` called `location.reload()`. On load, `pullMerge(true)` skipped
applying the server row for any key that was pending and uploaded the local row
over it. Two devices therefore took turns replacing each other: the acceptance
run lost 6 of 54 desktop events, reloaded the phone 12 times in three minutes,
and the phone completed only 5 grades.

### 1.3 SQLite statement leaks on error paths

The runtime permits 32 live SQLite statements. Several application callbacks
answered after `sqlite/prepare` without finalizing on `bind` or `step` failure:
`session-lookup`, `login-rate-check`, `login-lookup`, the session insert in
`login-ok`, `logout`, `sync-query`/`sync-loop`, `teacher-create2`,
`teacher-create-hash`, `teacher-list`, `teacher-progress`, and the background
rate-limit update. The runtime log confirms the trigger:

```text
glon: sqlite: request 1111 rejected: sqlite field 3 is 8302 bytes; the limit is 8192
```

An 8,302-byte login key (or an 8,300-byte username) makes `bind-text` fail; the
error callback returned without `sqlite/finalize`. Thirty-two such errors
exhausted the slots, after which every login answered 500 until a manual
restart. This is an **application** defect: the runtime correctly refused an
oversized field and kept running. No runtime change was needed.

Reproduced against the preserved SRS6 application: 40 duplicate-username
creations produced `32 × 409` and then `8 × 500`; the next login returned
`500 {"error":"login rate check failed"}`. Against SRS7: 1,000 error requests
produced `500 × 409` and `500 × 401`, and the next login returned 200.

### 1.4 Unbounded authentication bodies

`/api/login`, `/api/teacher/hash` and account creation form-decoded bodies of
any size allowed by `--http-max-body 65536`, then ran the percent decoder.
Measured cost on the -O0 build was about 0.73 ms per escape; an 8 KB
percent-encoded body blocked the single evaluator for about 6 s.

## 2. Implementation decisions

### 2.1 Upload generations and acknowledgement

Each pending row has a monotonically increasing **generation**. `queueChanges`
bumps it whenever that row's serialized lesson state or SRS row changes.
`flush()` captures the generation and a signature of the state it is about to
upload. A successful `PUT` deletes the pending key only if the generation is
unchanged; otherwise the key stays pending and a follow-up flush is scheduled
immediately (50 ms). `previous` is updated from the state that was actually
acknowledged, never from a newer local state.

The pending key set and the changed data are in `localStorage`
(`glon-cloud-pending-v1` and the learner profile). They therefore survive page
close, reload, network failure and server restart. `start()` flushes restored
pending keys after the first pull.

Status rules: `Syncing…` while a flush is active; `Synced.` only when
`pending.size === 0`; `Cloud save pending — N changes will retry` on failure.
The manual Sync button awaits the same path and cannot report `Synced.` early.

### 2.2 Conflict resolution

The server is the atomic acceptance point. A save is one UPSERT guarded by
`WHERE student_lessons.version = ?` and `RETURNING version`; it either commits a
new version or returns 409. It never accepts a blind overwrite. The UPSERT also
ORs `started`/`completed` and takes `MAX(last_slide)`, so even a matching-version
write from a stale device cannot lower a completion or move a learner back.

On 409 the client:

1. fetches all sync pages for the course (the await is the only suspension
   point; the profile is re-read afterwards so a concurrent local save is not
   overwritten by a stale object);
2. merges server rows into the local profile;
3. retries the row against the new version, up to five times with 50–250 ms
   spacing;
4. leaves the key pending if the conflict persists.

No page reload occurs on version conflict. The player's current slide is held
by the lesson iframe; `pullMerge` only updates the profile, so study position is
not reset. Completed lessons still open on their goals screen as before.

### 2.3 Merge semantics and ordering

- **Review events** are unioned by stable event `id`. Legacy events without an
  id are merged as a multiset by the maximum occurrence count in either copy;
  an identical retransmission is therefore idempotent while repeated legitimate
  Again events survive.
- **Event order** for reconstruction is `(ts ascending, id ascending,
  canonical JSON ascending)`. This is deterministic across devices.
- **Item state** for every `(itemKey, modality)` with events is rebuilt from the
  merged event list by replaying the same pure scheduler used for grading
  (`scheduler.glon`): interval, ease100, repetitions, due and lapse count are
  derived from the event union. Two devices holding the same events converge to
  identical states. Items with no events fall back to a rank merge
  (reps, interval, lapses, due) so legacy records are not discarded.
- **Lesson progress** is monotonic on both sides: client merge ORs
  `started`, `completed` and `reviewEnrolled`, takes the maximum `lastSlide`
  and the earliest `best`; the server UPSERT independently ORs
  `started`/`completed` and takes `MAX(last_slide)`. A completion cannot be
  traded away for a longer slide, and a stale device cannot move a learner
  backwards even if its version matches.

There is no explicit progress-reset operation in the current application, so
there is no reset semantics to preserve. If one is added later it needs a
tombstone or reset event; silently dropping history would be incorrect.

### 2.4 Statement lifecycle and authentication limits

Every SQLite error branch now finalizes its statement before responding, via
`app/finalize-respond` or an explicit `sqlite/finalize`. The rate-limit update
also finalizes both statements on all paths. `app/state-valid?`, `save-store`
and `finalize-respond` were already correct.

`/api/login`, `/api/teacher/hash` and POST `/api/teacher/students` reject a body
over **1,024 bytes** with 413 **before** form checking or decoding. Login also
rejects usernames outside 3–64 bytes with 401 before any SQL, so the runtime's
8,192-byte SQLite field limit cannot be reached. The 8,192-byte save-state limit
is unchanged.

### 2.5 Deployment configuration

- Runtime: `--http-max-body 12288`.
- Caddy: `request_body { max_size 12KB }`.
- Runtime build: **-O2** (`CFLAGS="-std=c17 -fwrapv -Wall -Wextra -O2"`).
- Caddy access log: `/var/tmp/glon-card-accounts-stage/access.log`, JSON,
  10 MiB roll, 5 files. The `filter` encoder deletes `Cookie`,
  `Authorization`, `X-CSRF-Token` and `Set-Cookie`; Caddy does not log bodies.
  The first sample log from the candidate build was purged after it revealed
  the CSRF header, the filter was added, and a fresh login/save was recorded.
  A grep for `password`, `csrf`, `glsa_session` and `cookie` in the new log
  returns 0.
- No database schema migration. The schema and all existing rows are unchanged.

## 3. Runtime and file identities

| Item | Identity |
|---|---|
| Runtime source | clean `a4133ff6` tree |
| Build | `make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server CFLAGS="-std=c17 -fwrapv -Wall -Wextra -O2"` |
| Binary | `/home/graham/scratch/glon-runtime-a4133ff6-o2/glon`, 350,128 bytes, SHA-256 `7010e32e60ada6583e264c54f7135156e4816890e08d842957fb31663099fa0e` |
| `modules/web.glon` | SHA-256 `d9437ad362e2f82a6d87d9fa93838bc5ebb23b9e1319dfb566400526e145f54b` |
| Application | `app9457.glon`, SHA-256 `d616d02a47278eba29e2325aa35cc74093ed10fe91b75d4142dfeec647aa7e4e` |
| `web/student/cloud.js` | SHA-256 `b6634fad821d2430b785a7734a1af405e41feaebcf5e92eb9c2c98095b8ae4fb` |
| `web/student/learner.js` | SHA-256 `04789591504ef80036ff94bfe6cb0af202b30a5ce9654984178b5b2424444448` |
| Caddyfile | SHA-256 `e40da85e2d44c297d7831da20a103abeb007ae1de2ab09d5d0e72a09e99042a7` |
| Served build | `20261210-srs7` |
| Caddy | v2.11.9 |

The process command line confirms the -O2 binary, `--http-max-body 12288`,
`app9457.glon` and the unchanged database/IO paths. `/proc/<pid>/exe` matches the
binary hash.

## 4. Regression results

All browser tests used 1.5 s artificial latency on every lesson save.

| Test | Result |
|---|---|
| Change during upload | pending 2, status `Syncing…`; after the in-flight upload, both changes uploaded; pending 0, `Synced.` |
| Review events after race + failed-save retry + two devices | 27 total, **27 unique**, 6 Again preserved; 0 duplicates |
| Retry idempotency | Failed save and page reopen uploaded the same events once |
| Retained SRS6 unit tests | `LEARNER_TESTS_PASS` and `CLOUD_RESTORE_TESTS_PASS syncCalls=1 history=5` against the SRS7 `learner.js`/`cloud.js` |
| Lesson completion during its own upload | completion arrived 350 ms into a 1.5 s upload; server kept `completed=1`, `last_slide=20` |
| Two contexts, same account | desktop and mobile contexts merged; no lost events |
| Same lesson row conflict | one device completed at slide 20, the other at slide 5; server row `completed=1`, `last_slide=20` (monotonic UPSERT) |
| Account switch A → B → A | B saw 0 A events; A's pending rows were restored and uploaded once |
| Page close, server restart | pending 2 → 0 after reopen; server has 1 event, 1 unique |
| 1,000 error-path requests | 500 × 409, 500 × 401; 48.0 s; login after 200; no restart needed |
| 2 KB auth body | 413 application JSON |
| 20 KB auth body | 413 at the edge/runtime |
| 9 KB save | 413 application JSON |
| 900-byte username | 401, no SQL bind |
| CSRF missing | 403 |
| Malformed JSON / unknown state key | 400 |
| Stale save version | 409 |
| Account isolation | session-scoped sync/save; no student parameter |
| Teacher authorization | student basic auth 401, teacher 200, forged `X-Glon-Teacher` with student auth 401 |

The SRS6 original app was also exercised: 40 duplicate creations gave 32 × 409
then 8 × 500, and login returned 500. This reproduces the acceptance blocker and
confirms the fix belongs in the application error paths.

## 5. Measured latency and resources

- 1 KB percent-encoded login: **0.407–0.456 s** on the deployed -O2 candidate
  (the SRS6 -O0 measurement was about 1.0 s; the 8 KB case fell from 6.1 s).
- Concurrent session probe during a 1 KB login (staging): median **0.386 s**,
  maximum **0.389 s**. The worst malformed request is about 0.44 s, below the
  1 s target on this host.
- 1,000 error-path requests: 47.2 s wall on staging (~21 req/s with scrypt-free
  paths); login remains available.
- Staging service memory after the tests: cgroup `MemoryCurrent` 37,969,920
  bytes, `MemoryPeak` 39,141,376 bytes; process RSS 42,968 kB. `NRestarts=0`;
  no crash, halt or unplanned restart occurred.
- Database: 544,768-byte backup before deployment; 27 existing students and 501
  existing lesson rows unchanged. Tests added one disposable student and a
  handful of rows only under that account.
- 9466 public Cantonese preview remains `20261210-fsi28-complete-01`; 9456 is
  the only changed service. Production, canonical runtime and frozen S1 were
  not touched.

## 6. Remaining limitations

- Conflict resolution is optimistic concurrency with a deterministic client
  merge. The server atomically rejects stale writes but does not itself union
  event arrays. A non-conforming client cannot overwrite an accepted row; it
  simply fails and must merge.
- Legacy id-less events use multiset semantics rather than global ids.
- Re-chunking an SRS history can leave older `__srs_h_*` rows on the server.
  They are harmless: every pull merges their events by id, and no delete endpoint
  exists. Storage growth is bounded by event count, not by lost data.
- Item states are reconstructed with the current scheduler. A future scheduler
  policy change would need a replay-compatibility version.
- `lastSlide` is a position; in a re-authored lesson the same number can land on
  a different card. Completion, score and SRS history are preserved.
- Rate limiting is per username: an attacker can still lock a known username for
  five minutes with wrong passwords. The 1,024-byte cap removes the evaluator
  denial-of-service, not that application-level lockout.
- Caddy access logs contain client IP, user agent and URI (no secrets). Privacy
  review should include the retention policy for `access.log`.
- This candidate is staging-only and is not declared production-ready.

## 7. Rollback

Application rollback (database untouched; no migration):

```sh
/var/tmp/glon-card-accounts-stage/rollback-srs7.sh
```

The script restores `app9455.glon`, the SRS6 `cloud.js`, `learner.js`,
`app.js`, version assets, `deploy-meta.json` and the SRS6 Caddyfile from
`/var/tmp/glon-srs7-build/orig`, then restarts the SRS6 runtime on
`--http-max-body 65536`. Pre-deployment database backup:

```text
/var/tmp/glon-card-accounts-stage/backups/accounts-pre-srs7-deploy-20261209T235557Z.db
```

The SRS6 release and the 9466 preview are untouched. If the database itself must
be restored, stop the staging service, copy the backup over
`private-card-accounts/accounts.db`, remove stale `-wal`/`-shm` files, and start
the service.

## 8. Source patches and tests

```text
integrations/glon-languages-card-lessons/patches/
  gl-srs7-cloud.js.patch
  gl-srs7-learner.js.patch
  gl-srs7-app.patch
  gl-srs7-version.patch
  gl-srs7-deploy-meta.patch
  gl-srs7-caddy.patch

tests/srs7/
  browser_race.js
  lesson_conflict.js
  account_switch.js
  restart_recovery.js
  server_regression.py
  concurrency.py
  README.md

tests/independent/srs6-claude/
  ACCEPTANCE-REPORT.md
  README.md   (provenance; original scripts were not recoverable)
```

The patches apply after the SRS5/SRS6 patch set. `gl-srs7-app.patch` modifies
`app9455.glon` in place; the deployment copies the result to `app9457.glon` and
points the transient unit at it, leaving the SRS6 file intact for rollback.
