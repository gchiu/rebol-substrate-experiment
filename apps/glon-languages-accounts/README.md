# Glon Languages accounts and progress (ACCT-R4)

Minimal student account and progress service for the existing Glon Languages
learner model.  It does not contain the lesson player or curriculum; those stay
in the Cantonese content application.

## What it does

- Individual student login with scrypt password verifiers.
- HttpOnly/Secure/SameSite=Lax sessions; tokens stored only as SHA-256 hashes.
- CSRF token required for logout and lesson writes.
- One JSON document per student/lesson in SQLite, plus:
  - started / completed;
  - resume position (`last_slide`);
  - a monotonically increasing per-lesson `version`.
- Cross-device restore through `/api/sync`.
- Stale writes are refused with HTTP 409 instead of overwriting a newer save.
- Teacher lesson-completion query.
- Consistent SQLite backup with `VACUUM INTO`.
- Existing spaced-repetition JSON is stored opaquely.  The server does not parse
  or reimplement the scheduler.

No attempt table, exercise table, charts, dashboards or per-question analytics.

## Build

The application runs on the canonical GPK-2 runtime (ACCT-R R2 `--http-bridge`
and R3 `--http-root`, design/gpk-2-acct-r 26e6f344) with the existing `server`
memory profile (1,048,576-cell managed heap; measured peak RSS 34.6 MiB with 2
workers and 44.1 MiB with the default 32 for 30 students).  It needs the
system SQLite 3 and OpenSSL 3 development files:

```sh
make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server
```

`--http-bridge` is required: handlers answer from sec/SQLite callbacks, which
run before the response is taken only in bridge mode.  `make acct-r4-test`
builds this binary and runs `tests/acct-r4/acceptance.py`.

If SQLite is in a non-system prefix, pass `SQLITE_CFLAGS` / `SQLITE_LIBS`.

## Run (isolated development)

```sh
mkdir -p /path/to/private/io
cd /path/to/private/io
/path/to/glon --http-bridge --host-bridge native \
  --http-cert /path/to/server.pem \
  --http-bind 127.0.0.1 \
  --http-max-body 65536 \
  --http-root /path/to/apps/glon-languages-accounts/web \
  --io-root /path/to/private/io \
  --allow-file-read --allow-file-write \
  /path/to/modules/web.glon \
  /path/to/apps/glon-languages-accounts/app.glon
```

Run from the private `--io-root` directory: `VACUUM INTO` uses the process
working directory for the backup filename.  The backup therefore lands beside
the database, not in the public web root.  The service unit should set
`WorkingDirectory` to that private directory.

The app listens on port 8443 in source.  The acceptance test copies the app and
replaces the port for an isolated loopback test.

See `glon-languages-accounts.service.example`: it uses `WorkingDirectory` equal
to the private `--io-root` and `UMask=0077`, so the SQLite database and backups
are not world-readable.  Keep the teacher routes behind Caddy basic auth.

## HTTP surface

Student:

```text
POST /api/login          username, password
POST /api/logout         session + CSRF
GET  /api/session                student + primary class enrolment + supplementaryCourses
POST /api/account/password       current_password, new_password, confirm_password
                                 (requires session + CSRF; revokes other sessions)
GET  /api/sync?course=…&after=…   lesson status + opaque SRS JSON, paged;
                                  course is checked against active class enrolment
PUT  /api/lesson?course=…&...     lesson, started, completed, slide, version;
                                  body is the lesson's SRS JSON; course is
                                  required and must match active class enrolment
```

Teacher (put behind the existing Caddy teacher basic-auth route):

```text
POST /api/teacher/students   username, display_name, password, class_id
GET  /api/teacher/classes    editions allowlist + classes with counts
POST /api/teacher/classes    name, course_id
POST /api/teacher/classes/manage   class_id, action=rename|archive|reactivate
POST /api/teacher/enrolments username, action=assign|end, class_id (assign)
POST /api/teacher/supplementary username, action=grant|revoke,
                              course_id (grant/revoke by user+course) or grant_id (revoke)
GET  /api/teacher/progress   optional class_id or course filter
GET  /api/teacher/students   optional status and class_id (or class_id=none)
POST /api/teacher/manage?username=...&action=reset (or edit/disable/enable)
POST /api/teacher/hash
POST /api/teacher/backup
```

The teacher routes require the internal `X-Glon-Teacher: 1` header as well as
the existing teacher-only Caddy basic-auth route.  Caddy adds that header only
after teacher authentication; direct loopback requests without it get 403.
Do not expose them directly. `POST /api/teacher/manage?username=...&action=reset`
issues a temporary password (salt/hash from `/api/teacher/hash`), sets the
student's `must_change_password` flag, revokes all existing sessions, clears
rate limits, and records a `password_events` row without any password material.
Student login reports `must_change_password`; while set, sync/lesson writes are
rejected with 403 until `POST /api/account/password` succeeds. Additive tables
`student_password_state` and `password_events` are created on startup with
`CREATE TABLE IF NOT EXISTS`; existing student/progress/session rows are not
altered. Both password change and administrator reset run in a single
SQLite `BEGIN IMMEDIATE` transaction with rollback on any write failure; the
self-service verifier update is conditional on the previously verified
salt/hash/parameters (stale updates return 409). These writes rely on the
existing `--http-bridge` single-request serialization of the SQLite
connection. See `docs/design/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01.md` and the
corrected pilot-11 candidate report `docs/design/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A.md`.

### Class enrolment (GL-LANGUAGES-CLASS-ENROLMENT-01 candidate)

Additive tables `course_editions`, `classes`, `class_enrolments` and `app_meta`
are created on startup with `PRAGMA foreign_keys=ON` verified before listening.
One active class enrolment per student is enforced by a partial unique index;
classes have immutable course identity from the server allowlist
(`cantonese-foundations` at `/student/`, `yue-for-mandarin-01` at
`/courses/mandarin/`). Existing active students are migrated once to a default
English class using the `class_enrolment_migration_01` marker; restarting does
not restore deliberately ended enrolments or recreate a renamed/archived default
class. Every `/api/session` re-reads the active enrolment; `/api/sync` and
`/api/lesson` derive/check the assigned course and return 403 for mismatch or
missing assignment (`/api/lesson` requires an explicit course so omitted-course
queued progress cannot be written to a new course). See
`docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md`.

### Supplementary self-study access (GL-LANGUAGES-CLASS-ENROLMENT-01A)

Additive table `supplementary_course_access` (`student_id`/`course_id` FKs,
active|revoked, granted_at/revoked_at/granted_by/revoked_by, CHECK timestamp
consistency, partial unique index one active grant per student+course, history
rows retained) is created with `CREATE TABLE/INDEX IF NOT EXISTS`. Authorisation
for `/api/sync`/`/api/lesson` is the union of the active primary class course
and active supplementary grants; explicit course remains required for writes,
and omitted reads use primary only. `/api/session` exposes
`supplementaryCourses: [{courseId,courseTitle,editionPath,grantId}]`; the
teacher student list includes active `supplementary` grants. Grant/revoke keep
primary class membership and all historical progress/SRS; revoking denies
read/sync and writes with 403 while preserving rows, and regranting restores
previous progress. See `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01A.md`.

### Integrated Mandarin edition (GL-LANGUAGES-MANDARIN-03)

The server's existing `course_editions` allowlist entry
`yue-for-mandarin-01` → `/courses/mandarin/` is now backed by the real
four-lesson Mandarin edition shell built by
`integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py`.
The same account server, session cookie, CSRF/password handling and per-course
sync/SRS are used; the Mandarin student/cloud UI is Simplified Chinese, with
independent progress/pending under `yue-for-mandarin-01`, shared teacher
grant/revoke authorization and rollback read-side safeguards. No additional
server schema/API is required for this milestone. See
`docs/design/GL-LANGUAGES-MANDARIN-03.md`.

Login failures are rate-limited per username: five failures lock that username
for five minutes.  Keep the outer shared student basic-auth during the first
rollout; remove it only after observing the rate limiter and migration.

## Storage limits and history

`glon_sqlite` limits one value to 64 KiB.  The client sends one lesson's SRS
JSON, and the server rejects a body over 52,000 bytes.  When syncing the
existing learner profile, keep all current mastery state (`interval`, `ease100`,
`reps`, `due`, `lapses`) and retain as much existing history as fits; older
history may be trimmed from the server copy.  The browser's local profile and
export remain the full history.  This bounds future review logs without
changing the scheduler.

## Test

```sh
make acct-r4-test
# or, with an already-built binary:
python3 tests/acct-r4/acceptance.py --glon ./glon --max-rss-mib 100
# class enrolment candidate (migration, constraints, atomicity, rollback, Pilot-11 regressions):
make class-enrolment-01-test
```

The test creates 30 students, logs them in, stores lesson completion and
position, restores from a second device, refuses a stale save, checks teacher
progress, exercises 10 simultaneous students, creates and verifies a backup,
revokes a session, and reports peak RSS.
