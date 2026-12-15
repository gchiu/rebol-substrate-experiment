# GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A — atomic password changes, reconciliation and pilot-11 candidate

Date: 2026-12-15
Branch: `account-management-01a`
Status: **corrected isolated candidate ready for independent acceptance;
production not deployed.**
Scope: isolated preview and disposable copies only. The live classroom
database, genuine accounts/progress, live web/app, production runtime and
SQLite were not modified. Frozen S1 and the existing runtime were not changed.

This report addresses every condition and finding from Claude's independent
acceptance of `account-management-01` at `e9b5ee47` and prepares build
`20261215-srs9-pilot-11` for re-acceptance.

## 1. Independent findings and corrections

| Finding | Correction |
|---|---|
| D2a: teacher reset fails unsafe (password replaced before revocation failure) | One `BEGIN IMMEDIATE` transaction now orders **revoke sessions → flag must-change → replace verifier → clear rate keys → record event**; any failure rolls all five back. |
| D2b: self-service failure after update reports 500 although password changed | Self-service verifier update, state clear, other-session revoke, rate clear and event insert run in one transaction; any failure rolls all of them back and the old verifier remains valid. |
| D1: stale verified credentials can overwrite a newer verifier | The verifier update is a conditional compare-and-swap on the exact `salt`, `hash`, `password_algo`, `n`, `r`, `p` values that were verified. If changed concurrently, the transaction rolls back and returns `409 "password changed concurrently; sign in again"` without overwriting the newer verifier. |
| Condition: publish/reconcile branch with its own deploy and rollback procedure | Branch history now merges the published pilot-10 commits and carries reproducible `deploy-pilot11.sh` / `rollback-pilot11.sh` with a rehearsal. |
| L2: rolling back to pilot-10 drops the forced change | Rollback revokes flagged sessions and installs `rollback_must_change_guard` so old pilot-10 cannot create sessions for flagged accounts; redeploy removes the guard and restores the forced change. |

## 2. SQLite transaction investigation and implementation

The existing SQLite vocabulary already supports transactions through
`sqlite/exec`: `glon_sqlite.c` passes the SQL text to `sqlite3_exec`, and
`tests/sqlite-g3d/sqlite_tests.c` already exercises `BEGIN`, `ROLLBACK`,
`COMMIT` and busy-lock reporting. `tests/acct-r4/edu.glon` already uses the
same `BEGIN` / `COMMIT` continuation pattern over the asynchronous SQLite
API. No runtime, C host, SQLite library or frozen S1 change was needed.

The account app is deployed with `--http-bridge`, where the runtime's main
thread enters Glon for **one HTTP request at a time** and drains all
sec/SQLite callbacks before taking the next request. On this single shared
connection, a handler's `BEGIN IMMEDIATE ... COMMIT` therefore cannot
interleave with another request. The app builds on that existing contract with
small continuation helpers:

- `app/tx-begin` → `sqlite/exec app/db "BEGIN IMMEDIATE"`;
- `app/tx-commit` → `COMMIT`, and on commit error attempts `ROLLBACK` before
  reporting failure;
- `app/tx-rollback` / `app/tx-abort-respond` → `ROLLBACK` then the error
  response; rollback failure (for example after a trigger's `RAISE(ROLLBACK)`
  already ended the transaction) is ignored while still returning the error;
- `app/db-bind` / `app/db-step-one` / `app/db-write` provide parameterized
  single-row/write continuations over `sqlite/prepare`, bind and step.

This resolves the previous per-request atomicity limitation for the password
writes (L4) under the required deployment mode; it does not make transactions
safe without the single-request bridge contract.

### Self-service flow (`POST /api/account/password`)

Authentication, CSRF, Origin, validation and current-password scrypt
verification stay as before. After verification and hashing the new password:

1. `BEGIN IMMEDIATE`.
2. Conditional verifier update:
   `UPDATE students SET salt=?,hash=?,... WHERE id=? AND status='active' AND password_algo='scrypt' AND salt=? AND hash=? AND n=? AND r=? AND p=? RETURNING id`.
   A missing row rolls back and returns 409.
3. Clear `must_change_password` for the student.
4. Revoke the student's **other** sessions (keep current session).
5. Delete the student's `u:` and `pw:` rate-limit keys.
6. Insert `password_events` (`student_change`, actor username, fixed detail).
7. `COMMIT`; any failure at steps 2–7 rolls back and returns 500 (except the
   CAS 409), leaving the verified old verifier and all other state intact.

### Administrator reset flow (`/api/teacher/manage?action=reset`)

Salt/hash shape is validated before the transaction. We do not read or return
existing password material. Then:

1. `BEGIN IMMEDIATE`.
2. Look up the student id (`SELECT id ...`), invalid/missing rolls back with
   400.
3. Revoke **all** sessions for the student.
4. Set `student_password_state.must_change_password=1`.
5. Replace the verifier (`RETURNING id` checked).
6. Clear the student's `u:`/`pw:` rate-limit keys.
7. Insert `password_events` (`teacher_reset`, actor `teacher`, detail
   `temporary_password`).
8. `COMMIT`; any failure rolls all writes back and returns 500.

Neither flow touches `student_lessons` (progress or opaque SRS JSON).

## 3. Failure-injection and CAS evidence

`tests/account-management-01a/resilience.py` runs a fresh isolated server and
injects SQLite `BEFORE` triggers (`RAISE(ABORT)` and one `RAISE(ROLLBACK)`)
on every write of both transactions:

- self-service: `students` update, `student_password_state` insert,
  `sessions` other-session update, `login_rate` delete, `password_events`
  insert (including rollback-raising trigger);
- administrator reset: `sessions` revoke, `student_password_state` insert,
  `students` verifier update, `login_rate` delete, `password_events` insert
  (including rollback-raising trigger);
- forced temporary-password change: `student_password_state` update.

For each failure it asserts the operation returns 500, the entire pre/post
snapshot is byte-for-byte unchanged (`students` verifier/status, password
state, every session row, rate rows, password events, every
`student_lessons` row including SRS JSON and timestamps), the old password
still signs in, existing sessions remain valid after a failed reset, and a
fresh connection can `BEGIN IMMEDIATE` (no transaction left open).

The deterministic CAS race starts a self-service change, updates the student's
verifier directly to a valid newer winner verifier during the two scrypt
operations (before the transaction's conditional update), then checks:

- response is 409 with `concurrently`;
- the winner salt/hash is not overwritten;
- old and stale-new passwords are rejected, winner password works;
- current session stays intact, no event is appended, progress/SRS remains.

Result: **89/89 checks passed — `ACCOUNT_MANAGEMENT_RESILIENCE_OK`**.
Evidence: `docs/design/account-management-01a/evidence/acceptance-resilience.txt`.
The earlier 72-check API acceptance also still passes:
`ACCOUNT_MANAGEMENT_API_OK` (`acceptance-api.txt`, 36.8 MiB HWM).

## 4. Preserving unsynchronised student progress

- Backend transactions never write `student_lessons`; every failure-injection
  snapshot compares all progress/SRS rows exactly, and the successful
  admin-reset/forced-change flow preserves them.
- The browser test now holds `PUT /api/lesson` with HTTP 503 while a local
  learner progress change is queued in `glon-cloud-pending-v1:<student>`.
  The queue is checked to survive the admin reset, the revoked-session reload,
  the forced temporary-password screen (progress hidden), and the forced
  change + reload. After upload is unblocked, the pending local lesson is
  uploaded and appears together with the previously seeded server progress and
  SRS. The test then disables/cleans its disposable preview accounts.
- Result: **`ACCOUNT_MANAGEMENT_UI_OK`** in
  `evidence/acceptance-browser.txt`.

## 5. Reconcile with the published pilot-10 baseline

`account-management-01a` was created from `account-management-01` and merged
`origin/design/glon-languages-policy` (published pilot-10 publication commits
`5840a4e8`, `a04831ad`, `8b199a86`; merge commit `4329871`). The accepted
commit `e9b5ee4` remains in history.

The candidate overlay is based directly on the published pilot-10 candidate
files, with only the account-management changes and the pilot-11 build bump:

| Candidate overlay file | Diff vs published pilot-10 candidate |
|---|---:|
| `app9457.glon` | +458 / −32 |
| `web/student/cloud.js` | +187 / −14 |
| `web/classroom/progress.html` | +9 / −3 |
| `web/student/index.html` | +12 / −12 (build string only) |
| `web/student/style.css` | 0 / 0 |
| `web/version.js` | +1 / −1 (build string) |
| `web/sw.js` | +1 / −1 (build string) |

Candidate `SHA256SUMS` (also checked by deploy preflight):

| File | SHA-256 |
|---|---|
| `app9457.glon` | `0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8` |
| `web/classroom/progress.html` | `c5875f49f1702106cd74165f1c1417fd8962f7397d12326bb0eabc538b0021ce` |
| `web/student/cloud.js` | `69690f9537241483fa69cbb41175c17fd4303776a99dab3af9e7728a619b15d5` |
| `web/student/index.html` | `3c17c1cdc6cb458b15eced7f384317a2bcb33857192aafe1f219f18698fbaa28` |
| `web/student/style.css` | `28f25ace95efb30afd72ec80a8f1ce5d670858bd9112e8c670d298aa41878666` |
| `web/sw.js` | `2776ebfcde492eb4d6858ef3f9090d12b68c8ae4d9da14e2a3a935f92e683c34` |
| `web/version.js` | `eb26988586c93876e86fbd247a4c8580f993e8b3fc92f4996c95163df7bf8c15` |

Published pilot-10 live baseline matches the recorded hashes (`app9457.glon`
`bd91527c…`, `cloud.js` `6b33ca56…`, `progress.html` `8311caba…`, etc.).
The repo source `apps/glon-languages-accounts/app.glon` keeps development port
8443; candidate `app9457.glon` uses live port 9455, as in the published
baseline.

## 6. Reproducible pilot-11 deployment and rollback

Prepared under `docs/design/account-management-01a/deploy/`:

- `deploy-pilot11.sh` SHA-256
  `55c30d97a0a1fa51c77367bede9e351443a3a23d01b389ccde995a5e3a976ee3`
  (release update: installs tutorial `tut-20261216a`; first version
  `0816958e…`);
- `rollback-pilot11.sh` SHA-256
  `dd49aeaa84ae2ed22694e1b6b1833c12652dd3baf3226c899a59fd4bc313e00f`;
- `DEPLOY-ROLLBACK.md` with `git archive` inputs, dry-run/apply, SQLite backup,
  smoke checks, rollback and re-deploy steps.

Deploy verifies the exact published pilot-10 live hashes, builds new web tree
beside live, backs up app + DB (integrity check), drops any rollback guard,
swaps by rename, starts the service and checks both build string and the new
password endpoint. Rollback by rename preserves the DB and progress, revokes
flagged sessions, installs `rollback_must_change_guard` to block old pilot-10
session creation for accounts awaiting mandatory changes, and leaves other
accounts normal. Re-deploy drops the guard and resumes the forced-change flow.

Rehearsal on a disposable hard-linked copy with synthetic DB:
**34/34 checks passed — `PILOT11_ROLLBACK_REHEARSAL_OK`**
(`evidence/acceptance-rollback-rehearsal.txt`), including live DB/files
unchanged.

Tutorial (release update, 2026-12-16): the deploy script now installs the
pilot-11 tutorial `tut-20261216a` (`design/gpk-2-acct-r` 9280c0a1,
`integrations/glon-languages-tutorial`) into the new web tree before the
build-string pass, as pilot-10 did, so the guide is no longer relabelled.
The rehearsal checks it is installed on deploy and restored on rollback:
**36/36 — `PILOT11_ROLLBACK_REHEARSAL_OK`**
(`evidence/acceptance-rollback-rehearsal-tutorial.txt`). The rollback
restriction for accounts awaiting a forced change is documented in
`deploy/DEPLOY-ROLLBACK.md`.

## 7. Isolated preview status

`/var/tmp/glon-account-management-01-preview` updated to candidate
build `20261215-srs9-pilot-11` on loopback backend `127.0.0.1:9496` / Caddy
`127.0.0.1:9497` (self-signed test cert only, not a teacher/student URL).
Preview copy cleaned of disposable `uiacct*` test accounts; copy retains its
5 active / 234 quarantined accounts. Live DB remains unmodified:
`5f30000ff5cc548db350e5b89efd8b0afd489ae7e433beb277374d3ff7766ed6`,
mtime `2026-12-14 08:07:21`. Live services 9455/9456 and candidate services
9470/9476 were not restarted or modified.

## 8. VPS root filesystem investigation (read-only; nothing deleted)

Measured 2026-12-15 ~18:15 UTC:

- `/dev/sda1`: 40G size, 36G used, **2.4G available, 94% used**.
- `/tmp` tmpfs: 987M size, 213M used (22%, within the <25% policy).
- Memory: 1.9Gi total, ~1.4Gi used, ~151Mi free, ~494Mi available; swap
  4.0Gi total, ~1.5Gi used.
- Top-level `/`: `/var` 17G (all `/var/tmp` 17G), `/home` 13G, `/usr` 2.7G,
  `/boot` 72M, `/etc` 4.5M.

### Largest consumers

| Path | Size | Notes |
|---|---:|---|
| `/var/tmp/glon-card-accounts-stage` | 3.9G | Active live account stage. `backups/` 2.0G; `candidate-pilot-06` 383M, `-07` 337M, `-08` 339M, `-09` 341M, `-10` 323M; live `web` 3.6M; private DB dir 28M. Active services use live DB/web and candidate-pilot-10 (9470/9476). |
| `/var/tmp/glon-fsi-preview-releases` | 3.2G | Explicitly retained FSI release/rollback roots (AGENTS.md). |
| `/var/tmp/emsdk` | 1.5G | Emscripten toolchain; no active service/cwd references observed. |
| `/home/graham/.cache/ms-playwright` | 1.8G | `chromium-1148` 549M + `headless_shell-1148` 309M; `chromium-1255` 414M + `headless_shell-1255` 282M; `webkit-2388` 256M; ffmpeg ~10M. |
| `/home/graham/glon-languages` | 2.0G | Active website (`web` 117M, `data` 201M), 11 retained `web.bak-*` ~1.2G, `backups` 543M. |
| `/home/graham/repos` | 3.2G | Many old Glon world repos plus active `glon-acct-r` (494M); large packs include `glon-worlds-base` 416M, `glon-worlds-clean` 435M, `rebol-substrate-experiment` 445M. |
| `/home/graham/.nvm` | 1.7G | Single active Node v24.22.3 installation (opencode/claude binaries inside). |
| `/home/graham/.wine` | 772M | No active process observed. |
| `/home/graham/git-backups` | 766M | Two 401M Nov-30 bundles (`rebol-substrate-experiment`, `glon-worlds-integration`). |
| `/home/graham/scratch` | 1.1G | Includes `gpk1-r0.mu8iW6` 434M and `gpk1-lineage.C6uYKs` 412M (large Git packs), plus ~300M older Claude scratch dirs. |
| `/var/tmp/opencode-archive-20261210` | 736M | Historical agent archive; AGENTS.md says keep until every unpushed commit is exported. |
| `/var/tmp/pw-browsers` | 700M | Shared browser toolchain used by current tests (`chromium-1255`/headless). |
| `/home/graham/.cache/agent-tmp` | 389M | `am01t.0oii` 314M, `buf02bench.Aqbl` 61M, smaller `am01`, `p10src`, `tut10` dirs (owner temp). |
| `/var/tmp/w510-ci-fix` | 436M | Older worktree with a 379M Git pack. |
| `/var/tmp/acct-r4-*` staging copies | ~1.1G | Dec-7 `acct-r4-languages-staging*`, verify/canonical/pilot stage trees (~135–136M each) plus rollback rehearsal 213M etc. |
| `/var/tmp/patchtest`, `accessible-patchtest`, `selective-patchtest`, `glon-selective-replay` | ~904M | Older temporary test trees (~212–240M each). |

### Potentially expendable after explicit approval and checks (not deleted)

No files were deleted. The following are candidates only; each needs the
AGENTS.md safety checks (no service/cwd/Caddy references, no unique
student/evidence data, Git reachability/unpushed-commit check, and preferably
an archive/hash comparison):

- `/var/tmp/glon-card-accounts-stage/candidate-pilot-06` through `-09`:
  ~1.4G of superseded candidate copies; `candidate-pilot-10` is active and
  must stay; live backups/DB and all `backups/` must stay until separate
  retention review.
- `/var/tmp/emsdk`: ~1.5G if confirmed no current WebAssembly/toolchain need.
- Old Playwright `chromium-1148` + `chromium_headless_shell-1148` in
  `~/.cache/ms-playwright` (~858M) and `webkit-2388` (~256M) if WebKit
  testing is not required. Keep the active 1255 browser and
  `/var/tmp/pw-browsers` while suites run.
- Older temporary/staging trees: `/var/tmp/w510-ci-fix` (~436M), patchtest/
  selective trees (~904M), old `/var/tmp/acct-r4-*` staging/verify copies
  (~1.1G), `/var/tmp/glon-srs9-stage` + `glon-srs9-segtest` (~346M),
  `/var/tmp/glon-srs9-deploy-20261210T125312Z` (~320M),
  `/var/tmp/glon-player-ux` (~326M), `/var/tmp/pyvenv` (~179M),
  `/var/tmp/glon-srs6-build` + `glon-srs6-runtime-test` (~238M), subject to
  evidence/rollback review.
- `/home/graham/git-backups` two bundles (~766M) after confirming all commits
  exist in current repos/remotes and no unique history is lost.
- `/home/graham/scratch/gpk1-r0.mu8iW6` and `gpk1-lineage.C6uYKs` (~846M) and
  `/home/graham/.cache/agent-tmp` old subdirs (~389M, subject to 7-day temp
  rule and no active use).
- `/home/graham/.wine` (~772M) if confirmed unused by any tool.

Rough potential reclaimable space in these candidates is **well over 8 GB**,
which would materially relieve the 94% root filesystem, but no deletion is
authorised by this task. Preserve: active service roots and cwds, live and
candidate-10 accounts DBs/backups, `glon-srs9-runtime`, `glon-prod-release-*`,
`glon-servernew2`, FSI stage/preview/releases/FSI25, website active roots and
all retained student/backup data, `/tmp/glon-accept-baseline`, independent
acceptance suites, OpenViking, `~/repos/glon-acct-r`, and the opencode archive.

## 9. Readiness for independent acceptance

Corrected candidate now has:

- atomic self-service and admin-reset transactions with full rollback on
  injected write failures;
- conditional verifier CAS preventing stale overwrite;
- preserved progress/SRS across backend failures and queued local browser
  progress across reset + forced change;
- safe rollback guard for must-change accounts plus redeploy restoration;
- reconciled published pilot-10 baseline history and reviewed candidate
  overlay hashes;
- reproducible pilot-11 deploy/rollback scripts and disclosure of the
  read-only VPS disk investigation.

Evidence files:
`docs/design/account-management-01a/evidence/acceptance-api.txt`,
`acceptance-resilience.txt`,
`acceptance-rollback-rehearsal.txt`,
`acceptance-browser.txt`.
