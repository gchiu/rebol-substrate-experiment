# GL-LANGUAGES-SRS6 — Application persistence corrections

Date: 2026-12-08
Scope: application and web only. The canonical Glon runtime, frozen S1 files,
server binary and production site were not modified.

Build: **`20261208-srs6`**
Git tag: **`gl-srs6`**
Integrated staging: **https://160.30.240.168:9456/student/**
Production: **not deployed** — independent acceptance testing remains pending.

---

## 1. Defects corrected

### 1.1 Restored review items lacked history arrays

The server deliberately stores item state without per-item history and keeps
history in bounded `profile.history` chunks. Restored item states were assigned
directly from the server, so `learner.review` failed at `st.history.push`.

The restoration contract now guarantees `history: []` on every restored
modality state (`Learner.ensureItemHistory` / `ensureItemHistories`). History
is still stored once in bounded chunk rows and is removed before item upload;
this does not create unbounded item records or a second persisted history.

### 1.2 History restoration collapsed identical events

Review events now carry a stable `id` (`crypto.randomUUID`, with a fallback).
`Learner.mergeHistory`:

- deduplicates events by `id`;
- merges legacy id-less events as a multiset, keeping the maximum occurrence
  count from either copy.

Repeated legitimate reviews with the same rating and day therefore survive;
retransmission of the same event remains idempotent. Existing history records
without ids remain valid and are not rewritten.

### 1.3 Oversized saves leaked SQLite statements

The save path now finalizes every prepared statement on bind, step and finalize
errors. A rejected or stale save cannot consume a statement slot. The 1,000
oversized-save test and the 100-stale-save test both finished with valid saves
still working.

### 1.4 Corrupt saves were accepted

The server now rejects, before storage:

- invalid UTF-8, using an explicit byte-level validator (overlong forms,
  surrogates and out-of-range sequences rejected);
- malformed JSON, using SQLite JSON1 `json_valid`;
- wrong root, `items`, `history`, `prefs` or `lesson` types;
- unknown top-level keys and unknown item/modality record types;
- invalid history entry types or unknown history keys;
- course/lesson identifiers that fail the existing name policy;
- item and history keys outside the course/lesson prefix.

The state bound is **8,192 bytes**, checked with `s/length` over the request
body bytes. The actual largest persisted row in staging is **5,291 bytes**.

The sync read path now returns `null` for legacy rows whose `state_json` is not
valid JSON, so one historical corrupt row cannot break a student's entire sync.

## 2. Changed files and patches

Application source is the ordered patch set in
`integrations/glon-languages-card-lessons/patches/`:

```text
gl-srs6-learner.js.patch   stable event ids and history merge
gl-srs6-cloud.js.patch     restore item history arrays; idempotent merge
gl-srs6-app.js.patch       migration merge without collapsing duplicates
gl-srs6-app.patch          server validation, 8,192-byte bound, finalization
gl-srs6-version.patch      build/cache bump to 20261208-srs6
```

The patches apply after the srs5/card patches and reproduce the deployed tree
exactly. Deployed application files:

```text
web/student/learner.js
web/student/cloud.js
web/student/app.js
app9455.glon
web/index.html
web/preview.html
web/student/index.html
web/sw.js
web/version.js
web/deploy-meta.json
web/style.css
```

## 3. Regression tests

### Isolated API server (copy of the staging database)

```text
100 stale-version saves                 409, then valid save 200
100 invalid-structure saves             400, then valid save 200
1,000 oversized saves                   413
20 concurrent legitimate saves          200
malformed JSON                          400, no row
invalid UTF-8                           400, no row
invalid course / lesson                 400, no row
repeated identical legacy history       2 events preserved
```

### Browser acceptance

```text
Complete lesson -> sync -> reload -> grade review
  PASS: fsi-01-day-01 completed and synced
  PASS: 15 restored item states had history arrays
  PASS: review graded after reload
  PASS: stable event id recorded
  PASS: 0 page errors

Pending save across temporary failure
  PASS: 2 pending rows survived 503 and reload
  PASS: uploaded and cleared after recovery

Legacy migration and chunk boundary
  PASS: canonical key migrated; two identical legacy events preserved
  PASS: 41 events uploaded as 40 + 1 chunk rows
  PASS: item row contains no history
```

### Live staging smoke test

```text
student page                    200
build                           20261208-srs6
teacher dashboard               200
existing student login          200
valid probe save                200
malformed JSON                  400
invalid UTF-8                   400
100 oversized saves             413
valid save after flood          200
disposable live account         removed
largest persisted row            5,291 bytes
```

The live probe used a disposable account, `srs6live`, which was deleted with
its rows after the test. A second disposable account, `srs6live2`, was used for
a full live browser run: complete `fsi-01-day-01`, sync, reload, restore 15 item
states with history arrays, grade a review (stable event id recorded), 0 page
errors. That account and its rows were also removed. Existing student rows were
not modified.

## 4. Staging deployment and backups

Staging database backups:

```text
/var/tmp/glon-card-accounts-stage/backups/accounts-20261208T085636Z-pre-srs6.db
/var/tmp/glon-card-accounts-stage/backups/accounts-20261208T091213Z-pre-srs6-deploy.db
```

`glon-accounts-staging.service` was restarted onto build `20261208-srs6`;
Caddy remains on port 9456 and the backend on 9455. Existing sessions and
student rows were preserved. The runtime binary
`/home/graham/scratch/glon-runtime-281a3d49/glon` was not rebuilt or modified.

## 5. Known boundary

The pre-existing runtime `sqlite/reply` machine-level fail-stop diagnostics
seen earlier on staging are recorded separately and were not changed: Claude is
independently fixing the recursive runtime web helpers. This pass only changes
the application persistence contract and validation.

No production deployment was made. Independent acceptance testing is required
before production.
