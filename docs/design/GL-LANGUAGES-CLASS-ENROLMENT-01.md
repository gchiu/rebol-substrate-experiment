# GL-LANGUAGES-CLASS-ENROLMENT-01 — teacher-controlled class and course-edition enrolment

> **Update 2026-12-16 — GL-LANGUAGES-CLASS-ENROLMENT-01A:** supplementary
> self-study course access (teacher grant/revoke, multiple authorised courses,
> primary membership retained, per-course pending/progress preservation,
> extended rollback read/write safeguards) and the preview mutable-inode
> isolation rule/tool are delivered in the same isolated Pilot-12 candidate.
> See `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01A.md`.
>
> **Update 2026-12-16 — GL-LANGUAGES-MANDARIN-03:** the approved
> `/courses/mandarin/` path is now the actual integrated four-lesson Mandarin
> edition shell with Simplified-Chinese account/cloud UI, shared Pilot-12
> authentication/sync, per-course progress/SRS/pending, offline service-worker
> cache and rollback read restrictions. See
> `docs/design/GL-LANGUAGES-MANDARIN-03.md`.
>
> **Update 2026-12-16 — Pilot-12 final acceptance preparation:** obsolete
> environment dependencies removed, independent preview TLS, retained synthetic
> fixtures, explicit isolation-reference failures, mandatory-password-change
> wording fixed in English/Chinese, password tutorial regression requirements
> added, and revoked-supplementary rollback read exposure made non-overridable.
> Current final counts: 70 rollback rehearsal, 19 isolation, 33 pre-acceptance,
> 201 Mandarin browser, 124 parent acceptance. See
> `docs/design/GL-LANGUAGES-PILOT12-FINAL-ACCEPTANCE-PREP.md`.


Date: 2026-12-16
Branch: `class-enrolment-01`
Status: **isolated candidate implemented and independently test-ready. No
production deployment, live database change, runtime change or new S1
primitive.** Mandarin cloud UI/content integration and production enrolment
remain a subsequent approved milestone.

Accepted design record:
`docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01-PROPOSAL.md`.
Candidate artefacts: `docs/design/class-enrolment-01/` (`candidate/`,
`deploy/`, `evidence/`).
Tests: `tests/class-enrolment-01/`.

## 1. Baseline verification

The starting point was verified as the published Pilot-11 candidate
(`docs/design/account-management-01a/candidate`, build
`20261215-srs9-pilot-11`) and the currently deployed staging copy:

| File | Published / live Pilot-11 hash |
|---|---|
| `app9457.glon` | `0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8` |
| `web/student/cloud.js` | `69690f9537241483fa69cbb41175c17fd4303776a99dab3af9e7728a619b15d5` |
| `web/student/app.js` | `c9e81accb288129af28b8a62af9ae4f31b4b852e279b79b14d9c01786a5594f6` |
| `web/classroom/progress.html` | `c5875f49f1702106cd74165f1c1417fd8962f7397d12326bb0eabc538b0021ce` |
| `web/student/index.html` | `3c17c1cdc6cb458b15eced7f384317a2bcb33857192aafe1f219f18698fbaa28` |
| `web/student/style.css` | `28f25ace95efb30afd72ec80a8f1ce5d670858bd9112e8c670d298aa41878666` |
| `web/version.js` | `eb26988586c93876e86fbd247a4c8580f993e8b3fc92f4996c95163df7bf8c15` |
| `web/sw.js` | `2776ebfcde492eb4d6858ef3f9090d12b68c8ae4d9da14e2a3a935f92e683c34` |

The published `docs/design/account-management-01a/candidate/SHA256SUMS`
verified byte-for-byte against the live staging files at start and end of
work. Live accounts services `9455/9456` were not restarted and the live
database was not modified (checked via SQLite backup and file state).

**Hardlink incident note (disclosed for audit):** while preparing the
isolated preview with `cp -al`, `student/app.js` was briefly shared by inode
with the live staging/backup tree and an in-place preview update propagated
the candidate patch to that inode. It was detected immediately, the original
Pilot-11 `app.js` bytes were reconstructed and the exact baseline hash
`c9e81acc…` was restored via a new inode on the live staging, backup and old
preview paths; live DB and services were not touched. Final preflight
(`evidence/deploy-preflight.txt`) verifies all live hashes match Pilot-11
again. Subsequent preview work used unlinked replacement copies.

## 2. What was implemented

### 2.1 Additive SQLite schema and migration

Created on startup with `CREATE TABLE/INDEX IF NOT EXISTS` alongside existing
tables (no existing table/row altered):

- `course_editions(course_id PK, title, edition_path UNIQUE, status CHECK)`
  seeded with the server-side installed-edition allowlist:
  - `cantonese-foundations` → `/student/` (existing English student URL)
  - `yue-for-mandarin-01` → `/courses/mandarin/` (approved eventual path)
- `classes(id PK, name UNIQUE COLLATE NOCASE, course_id REFERENCES
  course_editions, status active|archived, created_at, updated_at)` — class
  identity is separate from course identity so multiple classes can use the
  same edition; `course_id` is never editable through any API.
- `class_enrolments(id PK, class_id REFERENCES classes, student_id REFERENCES
  students, status active|ended, assigned_at, ended_at, assigned_by)` with
  CHECK constraint on `ended_at` and a partial unique index enforcing at most
  one active class per student. Ended rows are retained as history.
- `app_meta(key PK, value)` holding `default_class_id` and the one-time
  migration marker `class_enrolment_migration_01`.

Startup sets and verifies `PRAGMA foreign_keys=ON` (refuses to listen if not
`1`) and sets `PRAGMA busy_timeout=5000` so concurrent SQLite backup/tooling
locks do not produce spurious transaction failures. Initial migration runs
once inside a transaction: creates the default `English (default)` class,
records its id, assigns every active legacy student to it, and writes the
marker. Restarts are idempotent: they do not recreate a renamed/archived
default class and do not restore deliberately ended enrolments. Disabled
legacy accounts are not enrolled. Student IDs, password verifiers, sessions,
progress/SRS, password state and events are preserved exactly.

### 2.2 Server enforcement and teacher API (`apps/glon-languages-accounts/app.glon`)

- `/api/session` returns `enrolment: {classId, className, courseId,
  courseTitle, editionPath}` or `null`, resolved from live DB tables on every
  request. Unauthenticated returns `{"student":null,"enrolment":null}`.
- `/api/sync` revalidates active enrolment on every request; no enrolment
  returns `403 no class assigned`; a mismatched explicit `course` returns
  `403 course not assigned`. Omitted course on read uses the assigned course
  (Pilot-11 compatibility; no write occurs).
- `/api/lesson` PUT requires explicit `course`; omission returns `403 course
  required`, mismatch returns `403 course not assigned`, no enrolment returns
  `403 no class assigned`. Thus old queued progress omitting or naming a
  previous course cannot be written to a newly assigned course. State
  validation binds the assigned course prefix.
- Additive teacher routes (behind existing teacher header/origin checks):
  - `GET /api/teacher/classes` — editions and classes with immutable
    `course_id`, `course_title`, `edition_path`, status, active/total
    enrolment counts.
  - `POST /api/teacher/classes?name=…&course_id=…` — allowlist-only edition,
    unique name (case-insensitive), single atomic INSERT.
  - `POST /api/teacher/classes/manage?action=rename|archive|reactivate&class_id=…`
    — rename checks uniqueness; archive only when active enrolments = 0;
    archived classes reject assignments; reactivate restores active status.
  - `POST /api/teacher/enrolments?username=…&action=assign|end&class_id=…` —
    assign/transfer is one `BEGIN IMMEDIATE` transaction ending the prior
    active row (if different class) and inserting a new active row; same-class
    assignment is idempotent; `end` sets status ended without changing student
    status/password/sessions; all history rows are retained. Student must
    exist; archived/unknown class rejected.
  - `POST /api/teacher/students` accepts `class_id`; account creation and
    active enrolment insert are one transaction (injected failure rolls both
    back). Omitted `class_id` falls back to the recorded default English class
    for Pilot-11 API compatibility; the dashboard requires explicit selection.
  - `GET /api/teacher/students` adds active class/course fields and supports
    `class_id=N` or `class_id=none` (unassigned), plus existing status filter.
  - `GET /api/teacher/progress` adds class/course metadata per student and
    supports `class_id=N` (active roster of that class, progress for its
    course) or `course=…` (historical per-course progress across active
    students), rejecting mismatched/unknown filters.
- Existing Pilot-11 password-change, temporary-password reset, forced change,
  CSRF/rate-limit/session protections and backup route were preserved; password
  transaction code was not rewritten.

### 2.3 Student client (`integrations/glon-languages/student/cloud.js` + app.js patch)

- Course sync identity comes from `session.enrolment.courseId`, not
  `window.__GLON_COURSE_ID`; the static page edition is still checked so a
  student assigned another edition gets an explanatory locked panel with the
  assigned edition path **and no language/course selector**.
- Unassigned students (no active enrolment, e.g. after enrolment ended) see
  explanatory panels in the cloud slot and main panel ("No class assigned …
  ask your teacher"), cannot sync/save, and keep their account/password.
- Pending local queue keys stay prefixed by their originating course:
  - transfer to another course preserves previous-course pending keys and
    local profile rows under the old course id (never discarded, relabelled or
    merged); only active-course keys upload;
  - uploads/requests are explicit-course; a stale old-course request is
    rejected `403` by the server and revalidates session;
  - returning to a former class restores its server progress and uploads its
    preserved pending queue;
  - offline auth/last-account record now stores the enrolment context so
    offline unlock resumes the correct course; unassigned/must-change accounts
    clear offline verifier as before.
- Login-form rendering no longer wipes in-progress input when the async
  session check finds no session.
- `patches/class-enrolment-app.js.patch` adds unassigned/edition-mismatch
  wording to the shared locked main panel (candidate `web/student/app.js`).

### 2.4 Teacher dashboard (`integrations/glon-languages/classroom/progress.html`)

- Classes table shows class name, course edition title + `course_id` +
  edition path, status, `active / total` enrolment count; actions Rename,
  Archive/Reactivate; create-class form with edition allowlist select.
- Students table shows display name + username, status, active class + course
  edition, existing Edit/Disable/Enable/Reset password actions plus class
  select + Assign class and End enrolment controls; class filter including
  Unassigned; Create student form requires class selection with edition label.
- Progress table has class-view and course-history filters and displays active
  class, course edition, started, completed, last update; historical
  per-course progress remains visible after transfers.
- Existing teacher authentication/origin checks and safe prompt/confirm UX
  retained; no password material rendered.

## 3. Candidate identity and deployment/rollback

Candidate: `docs/design/class-enrolment-01/candidate` (build
`20261216-srs9-pilot-12`). `SHA256SUMS` lists all eight overlay files
(`app9457.glon`, `web/classroom/progress.html`, `web/student/app.js`,
`web/student/cloud.js`, `web/student/index.html`, `web/student/style.css`,
`web/version.js`, `web/sw.js`).

Prepared scripts:
`docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh`
(`a70ca086…`), `rollback-class-enrolment-01.sh` (`425134c1…`), and
`DEPLOY-ROLLBACK.md`.

- **Deploy preflight:** verifies exact published Pilot-11 live hashes
  (including `app.js`), candidate SHA256SUMS/build string, app port and free
  space; dry-run changes nothing. Apply builds a hardlinked new web tree,
  backs up app + SQLite DB (integrity checked), drops any rollback guards,
  swaps app/web by rename, starts service, and smoke-checks build/password/
  classes endpoints.
- **Rollback safety:** restores Pilot-11 app/web by rename while preserving
  DB/session/progress. It **refuses** to roll back when any active enrolment
  uses a non-default course (e.g. Mandarin) unless
  `--allow-active-nonenglish` is explicitly passed. Rollback always installs
  `student_lessons` INSERT/UPDATE triggers requiring a matching active class
  enrolment (so Pilot-11 cannot write progress for unassigned students or
  mismatched courses); forced rollback revokes active non-default sessions.
  Re-deploying class-enrolment drops the guards and restores HTTP 403
  enforcement. The rehearsal verifies refusal, explicit forced guard,
  preservation of active English sessions/progress, blocking of unassigned/
  mismatched writes, and re-deploy restoration.

## 4. Verification evidence

All tests used synthetic students and isolated databases/preview; no live DB
or production deployment. Evidence under `docs/design/class-enrolment-01/evidence/`:

| Suite | Result | Evidence |
|---|---|---|
| Class/enrolment acceptance (migration from Pilot-11 + restart/idempotence, class CRUD, 403 enforcement, separate/historical progress, constraints, injected atomic failures, password protections) | **124/124 PASS**, `CLASS_ENROLMENT_ACCEPT_OK` | `acceptance.txt` |
| Deployment/rollback rehearsal | **48/48 PASS**, `CLASS_ENROLMENT_ROLLBACK_REHEARSAL_OK` | `rollback-rehearsal.txt` |
| Candidate browser acceptance (desktop teacher dashboard + student multi-device offline transfer + unassigned/edition messages + UI CRUD/filters) | **49 PASS**, `CLASS_ENROLMENT_BROWSER_OK` | `browser.txt` |
| Shared-device privacy P1–P7 adaptation | **26/26 PASS**, `CLASS_ENROLMENT_PRIVACY_OK` | `privacy.txt` |
| Pilot-11 API regression (`tests/account-management-01/acceptance.py`) | **72/72 PASS**, `ACCOUNT_MANAGEMENT_API_OK`, 36.7 MiB HWM | `pilot11-acceptance.txt` |
| Pilot-11 atomicity/CAS resilience (`tests/account-management-01a/resilience.py`) | **89/89 PASS**, `ACCOUNT_MANAGEMENT_RESILIENCE_OK` | `pilot11-resilience.txt` |
| Pilot-11 browser regression (password reset/forced change/pending progress/UI) | `ACCOUNT_MANAGEMENT_UI_OK` | `pilot11-browser.txt` |
| Deploy preflight dry run | preflight ok, dry run nothing changed, live hash baseline verified | `deploy-preflight.txt` |
| Frozen S1 check | OK, unchanged | `frozen-s1.txt` |

Specific evidence points:

- **Migration:** old Pilot-11 seeded DB with active/disabled/must-change
  students and progress/SRS; candidate start created new tables/seed, migrated
  only active students to default class, preserved IDs/verifiers/sessions/
  password state/events/lessons byte-for-byte; repeated restart with renamed
  default class and deliberately ended enrolment did not restore/recreate.
- **Atomicity/failure injection:** triggers injected on `class_enrolments`
  UPDATE (end prior) and INSERT (ABORT/ROLLBACK), and on account creation
  enrolment insert; every case returned 500/failed with whole snapshot
  unchanged (students/sessions/lessons/classes/enrolments/password state/
  events) and no open transaction. Duplicate username create preserved all
  tables.
- **Database constraints:** `PRAGMA foreign_keys=ON` verified in schema tests;
  direct SQLite FK/CHECK/partial-index tests rejected invalid course edition,
  invalid class status, unknown class/student enrolment, second active
  enrolment and ended enrolment without `ended_at`; `foreign_key_check` clean;
  server refuses to listen unless runtime FK pragma is 1.
- **Course access:** explicit wrong/forged course, omitted PUT course, and
  no-enrolment requests all return 403 with specific errors; stale old-course
  requests after transfer return 403 while new-course requests succeed;
  same-course class transfer keeps progress; returning to former class
  restores old progress/SRS; separate courses retained in teacher history.
- **Multi-device/offline browser:** Device 1 queued unsynchronised English
  progress offline; teacher transferred to Mandarin; Device 2 online saw
  Mandarin enrolment and stale English requests returned 403; Device 1 reload
  preserved old pending key/local rows without merging into Mandarin; transfer
  back restored old progress and uploaded pending queue; ended-enrolment
  student stayed active but saw no-class message; assigned Mandarin student on
  English URL saw edition/path message, no selector, and locked progress.
- **P1–P7 privacy:** signed-out hiding, A/B isolation, stale-tab lock/pending
  preservation, stale CSRF/missing CSRF 403 fence, legacy/poisoned profile
  migration, PBKDF2 offline unlock+sync, and back/forward restore after
  sign-out all passed on the candidate preview.

## 5. Isolated preview, disk usage and artefacts

Isolated candidate preview (not a user-facing production URL):
`/var/tmp/glon-class-enrolment-01-preview` loopback backend `9498` / Caddy
test edge `9499` (self-signed test certificate); fresh synthetic DB restored
from the existing isolated preview copy after testing: **5 active / 234
quarantined students, 1 default class, 5 active migration enrolments, 2 course
editions, 0 rollback triggers**. The retired-reference isolation comparison uses the retained
`/var/tmp/glon-card-accounts-stage/web.pre-pilot11-20261215T212126Z` tree and
retained synthetic fixture `/var/tmp/glon-pilot12-fixtures/`; no account-management
preview dependency remains. Live staging `9455` was not changed.

Measured 2026-12-16 after clean preview reset:

- `/tmp`: 209M / 987M (22%); `/` 25G used / 40G, 14G available (65%).
- Combined `du` of old preview + new preview: old preview 318,068 KiB, new
  candidate preview only **2,952 KiB incremental allocated** (~2.88 MiB; web
  uses hard links to the existing preview base assets, with unlinked copies
  for changed candidate files, plus copied synthetic DB ~204 KiB and new
  files). Logical alone `du` of the preview path is ~318,784 KiB because
  hardlinked shared assets count when traversed alone; no duplicate base
  assets were copied.
- New repo artefacts: `docs/design/class-enrolment-01` ~420 KiB (including
  candidate overlay/evidence), `tests/class-enrolment-01` ~120 KiB, app.js
  patch ~4 KiB. Incremental storage is far below 50 MB.
- No production/live deployment, no live DB change, no runtime/S1 change, no
  new S1 primitives. No old preview or live artefact was deleted; repeated
  testing only replaced the isolated candidate preview tree and used
  disposable temp DBs under `/var/tmp` removed by the tests. Followed
  artefact-retirement policy: no active/student/backup/evidence paths removed.

Service/isolation checks: root Caddy and live accounts services unchanged; live
staging hash preflight still exact Pilot-11; frozen S1 unchanged.

## 6. Limitations / subsequent milestone

- This milestone delivers class-management foundation, server enforcement,
  student client pending/offline safety and teacher dashboard in an isolated
  candidate only.
- Mandarin cloud integration and production enrolment are explicitly not
  deployed; the allowlist maps the future path `/courses/mandarin/` and the
  student client shows the assigned-edition lock/path message when the current
  English page does not match, but no Mandarin static edition is installed at
  that path yet. Full automatic edition routing/static shell integration is the
  subsequent approved milestone.
- Lesson assignment/scheduling are intentionally not implemented; the
  class/enrolment schema keeps class identity distinct from course identity and
  retains historical per-course progress/enrolments, which supports later
  lesson assignment without migration.
- For Pilot-11 API compatibility, POST student creation without `class_id`
  uses the recorded default English class; the dashboard create form requires
  class selection. This can be made strict in a later approved change without
  schema impact.
- Under forced rollback to Pilot-11, SQLite write guards preserve course-write
  restrictions and non-default sessions are revoked, but Pilot-11 cannot
  enforce HTTP 403 or read-side edition routing; normal rollback is refused
  while Mandarin/non-default enrolments are active.

## 7. Reproduce

```sh
# API, migration, constraints, injected failures, rollback rehearsal, Pilot-11 regressions
make class-enrolment-01-test
# or with existing runtime binary:
python3 tests/class-enrolment-01/acceptance.py --glon /var/tmp/glon-srs9-runtime/glon-o2
python3 tests/class-enrolment-01/rollback_rehearsal.py
# isolated preview browser suites (requires preview 9498/9499 running):
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
CLASS_PREVIEW_BASE=https://127.0.0.1:9499 \
CLASS_PREVIEW_TEACHER_FILE=/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt \
node tests/class-enrolment-01/browser.js
# same env for tests/class-enrolment-01/privacy.js
```
