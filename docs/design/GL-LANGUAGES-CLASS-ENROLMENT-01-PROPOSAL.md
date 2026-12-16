# GL-LANGUAGES-CLASS-ENROLMENT-01 — teacher-controlled class edition assignment

> **Update 2026-12-16:** operator approved the direction with the stated
> decisions; the isolated candidate implementation and acceptance evidence are
> in `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md` and
> `docs/design/class-enrolment-01/`. The same Pilot-12 candidate was extended
> by GL-LANGUAGES-CLASS-ENROLMENT-01A (supplementary self-study access and
> preview mutable-inode isolation hardening): see
> `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01A.md`. This proposal remains the
> original design record; no production deployment or live database change
> has been made.


Date: 2026-12-16
Status: **design proposal only — not implemented. No schema, API, database or
production change has been made.** Implementation requires operator approval
of this proposal.

## 1. Goal and requirements

The existing accounts/classroom platform has one student account server and
one English course edition (`cantonese-foundations`). The Mandarin edition
course is `yue-for-mandarin-01`. The next step is for a teacher to control a
student's course edition through class assignment, while preserving:

- **One student account** — username/password/session remains in the existing
  accounts service; no separate Mandarin account server.
- **Edition determined by class** — each class is tied to one course edition;
  the student's active class determines `course_id` and the edition content
  the student loads.
- **Separate progress per course** — the same student account can have
  progress in `cantonese-foundations` and `yue-for-mandarin-01` without
  collisions; moving class does not delete or merge old progress.
- **No student language selector** — the learner never chooses an edition in
  the UI; the server resolves the active enrolment and directs the learner to
  the assigned edition.
- **Reuse the existing same-origin platform** — the existing accounts app,
  SQLite database, teacher classroom dashboard, authentication, CSRF/origin
  checks and backup flow remain the single system.
- **No change to live English course content or production without approval.**

## 2. Investigation findings (current implementation)

Verified from the repository and staging copies on 2026-12-16:

1. **Schema** (`apps/glon-languages-accounts/app.glon`):
   - `students`, `sessions`, `student_lessons`, `login_rate`,
     `student_password_state`, `password_events`.
   - `student_lessons` already has composite primary key
     `(student_id, course_id, lesson_id)` and a `student_id` index, so course
     separation by `course_id` already works at storage level.
   - There are no class, course-edition or enrolment tables.
2. **Server course handling** (`apps/glon-languages-accounts/app.glon`):
   - `app/course: "cantonese-foundations"` is the default hardcoded course.
   - `GET /api/sync` and `PUT /api/lesson` accept optional `course` query
     values validated only syntactically (`app/valid-course`, 1–96 name bytes),
     falling back to `app/course`. A client can therefore write any valid
     course id today; the server does not enforce an assigned edition.
   - SRS/state validation already binds the expected course and lesson
     prefixes (`state-check-sql` with `?2`/`?3`), which is useful for enforcing
     the assigned course.
   - `GET /api/session` returns the student/session identity only; it carries
     no class or course edition.
   - Teacher routes exist for list/create/edit/reset/disable/backup and
     progress (`/api/teacher/students`, `/api/teacher/manage`,
     `/api/teacher/hash`, `/api/teacher/progress`, `/api/teacher/backup`),
     protected by the existing teacher header/origin checks (Caddy teacher
     auth injects `X-Glon-Teacher`; POST checks same-origin).
   - `GET /api/teacher/progress` accepts an optional `course` filter, but the
     dashboard calls it without one; its SQL sums across all courses per
     student and shows only started/completed/last-updated totals.
3. **Teacher dashboard** (`integrations/glon-languages/classroom/progress.html`):
   - Lists active students/progress, creates accounts, edits, disables/enables
     and resets passwords. It has no class or edition controls and does not
     pass a course filter to progress.
4. **Student cloud sync** (`integrations/glon-languages/student/cloud.js`):
   - `const courseId = () => window.__GLON_COURSE_ID || "cantonese-foundations"`
     chooses the course from the page/edition rather than from the signed-in
     student's server-side enrolment.
   - `fetchRows` and `uploadLesson` send `course` to `/api/sync` and
     `/api/lesson`; local profiles and SRS keys are kept per course, but only
     for the static course id of the loaded page.
5. **Static edition shells**:
   - English and the Mandarin experimental preview are separate static roots
     (`web/` vs. `/var/tmp/glon-fsi-mandarin-01-preview/`), served under the
     same trusted preview/account host in the eventual deployment model. The
     Mandarin preview currently has local path-scoped storage and no
     `cloud.js` integration yet.
6. **Live data**:
   - Production/staging `accounts.db*` files retain their 2026-12-07
     timestamps; nothing was changed during this investigation.

## 3. Proposed data model (additive, backward compatible)

Add two tables in the existing accounts SQLite database. All existing tables
and rows are preserved. Suggested DDL (to be implemented only after approval):

```sql
CREATE TABLE IF NOT EXISTS classes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'archived')),
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS class_enrolments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  class_id INTEGER NOT NULL REFERENCES classes(id),
  student_id INTEGER NOT NULL REFERENCES students(id),
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'ended')),
  assigned_at INTEGER NOT NULL,
  ended_at INTEGER,
  assigned_by TEXT NOT NULL DEFAULT 'teacher'
);

CREATE INDEX IF NOT EXISTS class_enrolments_student
  ON class_enrolments(student_id, status);
CREATE INDEX IF NOT EXISTS class_enrolments_class
  ON class_enrolments(class_id, status);
-- At most one active class per student; history rows remain for audit.
CREATE UNIQUE INDEX IF NOT EXISTS class_enrolments_one_active
  ON class_enrolments(student_id) WHERE status = 'active';
```

### Course edition registry

Allowing arbitrary `classes.course_id` strings would repeat the current
client-controlled course weakness. The teacher API must validate
`course_id` against a server-side **allowlist of installed editions** (for
example a small `course_editions` table or a constant map in the accounts app
containing `course_id`, display title, and static edition base path such as
`/` for `cantonese-foundations` and `/experimental/mandarin-01/` for
`yue-for-mandarin-01`). A new edition is added by an explicit operator
configuration change, not a free-form teacher field or open redirect.
`edition_path` is always resolved server-side from that allowlist.

### Enrolment rules

- Default class `English — default` with `course_id = 'cantonese-foundations'`
  is created during migration and assigned as the active class to every
  existing active/valid student who has no active enrolment. Existing disabled/
  archived accounts keep status and receive no active enrolment; if re-enabled
  without an explicit class, the teacher UI requires choosing one (or an
  explicit default can be offered).
- A student has at most one active enrolment. Assigning a student to a
  different class ends the previous enrolment (`status='ended'`, `ended_at`)
  and inserts a new active row in one transaction. The old course's
  `student_lessons` rows are untouched.
- A class has one immutable `course_id` after creation. To change a class's
  edition, create the new class and move students; this keeps class history and
  avoids silently changing mid-term meaning.
- Archiving a class is allowed only with no active enrolments (or the UI
  requires moving/ending them first).
- Teacher-created students may be assigned a class in the create form; if
  omitted, the default English class is used only when that is the intended
  operator policy (proposed: explicit class selection in the form with the
  default class preselected).

## 4. Proposed server/API behaviour

All endpoints remain in the existing same-origin accounts app
(`apps/glon-languages-accounts/app.glon`); no new service or port is added.

### Session and enforcement

`GET /api/session` (authenticated) additionally returns the active enrolment,
resolved from the database (never from client input):

```json
{
  "student": { "...existing fields..." },
  "enrolment": {
    "classId": 2,
    "className": "Mandarin Beginners",
    "courseId": "yue-for-mandarin-01",
    "editionPath": "/experimental/mandarin-01/"
  }
}
```

If no active enrolment exists, `enrolment` is `null` and the learner UI shows
an account/class message without a selector; the teacher must assign a class.
(No silent fallback to an arbitrary edition for a signed-in student.)

- `GET /api/sync` and `PUT /api/lesson`: derive `course_id` from the student's
  active enrolment; reject explicit `course` values that differ from the
  assigned course with `403 {"error":"course not assigned"}` (or ignore and
  force assigned course — proposed: **reject mismatches** so stale clients
  surface a clear error and cannot write to another edition). If the request
  omits `course`, still use the assigned course rather than the hardcoded
  global default. State validation prefixes use the assigned course.
- On login/session bootstrap, the student shell fetches `/api/session`, reads
  the server-assigned edition, automatically redirects/navigates to the
  assigned edition path when needed, and sets the edition's course id from
  the session response. **No language selector is shown.** The static edition
  root continues to serve its own curriculum/bundles/audio, but `cloud.js`
  no longer trusts `window.__GLON_COURSE_ID` alone; it uses the session's
  `enrolment.courseId` and rejects a missing/mismatched enrolment.
- The Mandarin edition's local path-scoped storage remains isolated per path;
  when it is wired into cloud sync, local profile/SRS rows are uploaded under
  `yue-for-mandarin-01` and are restored independently from English rows.
  Moving a student between classes changes the active course for future sync
  only; both courses' server rows remain retrievable by the teacher and if the
  student is moved back, their old course progress is available again.

### Teacher class/enrolment API (same teacher auth/origin checks)

Proposed routes (names can be adjusted during implementation review):

- `GET /api/teacher/classes` — list classes `{id, name, courseId, courseTitle,
  status, activeStudents}`; optionally include course editions allowlist.
- `POST /api/teacher/classes` — body/query `name`, `course_id`; validates
  name uniqueness and allowlisted `course_id`, creates class, returns id.
- `POST /api/teacher/classes/manage` — actions `rename`, `archive`,
  `unarchive`; rejects course change; archived class cannot receive active
  enrolments.
- `POST /api/teacher/enrolments` — `username`, `class` (or class id), optional
  action; validates student exists and class is active; atomically ends prior
  active enrolment and creates new one; returns previous/new class/course.
- `GET /api/teacher/progress` — retain existing shape for compatibility, add
  optional `class`/`course` filters and include `class_id`, `class_name`,
  `course_id` per student (or add `/api/teacher/class-progress` if a smaller
  response shape is preferred). The dashboard calls it with the selected
  class/course filter so totals no longer mix editions. Progress SQL groups/
  filters by assigned `course_id`; existing per-course rows stay visible to
  the teacher through filter controls.
- `POST /api/teacher/students` (create) — accept optional `class`/`class_id`;
  validate and create active enrolment in the same transaction as the student
  record. Existing clients without `class` can still be supported temporarily
  via the default English class, gated by approval.

## 5. Teacher dashboard changes

Extend `integrations/glon-languages/classroom/progress.html` (same page and
teacher authentication):

- Add a **Classes** section listing class name, course edition title,
  active-student count and status; controls to create a class (select from
  allowlisted editions), rename, archive/unarchive.
- In the student list/manage table, show each student's active class and
  course edition, add an **Assign class** control (select from active classes)
  and show the previous enrolment result when moved. Student creation includes
  a class select.
- Progress view has a class/course filter (default all or default English
  class; proposed default: active class filter with an explicit “All classes”
  option) and clearly labels course edition so English and Mandarin totals are
  never conflated.
- Keep existing create/edit/reset/disable/enable/backup actions unchanged.

## 6. Migration, rollout and rollback (after approval only)

1. **Backup first**: use the existing teacher/VPS DB backup mechanism and
   record pre-change `accounts.db`/WAL/SHM checksums and timestamps.
2. **Schema migration**: additive `CREATE TABLE/INDEX IF NOT EXISTS` on
   startup or explicit migration step; create default English class; insert
   active enrolments for existing active students without one in a transaction.
   Do not modify existing `student_lessons` rows or course ids.
3. **Server enforcement phase**: deploy session enrolment + course enforcement
   while `cloud.js` still sends the edition's course. Existing English clients
   continue with default class assignment; verify session/API tests before
   enabling Mandarin cloud sync.
4. **UI phase**: update teacher dashboard and create form; verify class CRUD,
   assignment/move, archive, progress filter and audit history.
5. **Mandarin integration phase**: wire the Mandarin preview/edition into the
   same account shell/sync (separate approved milestone) and run browser tests
   for: login -> automatically routed to assigned edition (no selector),
   completion writes under `yue-for-mandarin-01`, English progress preserved,
   teacher moves student to another class -> edition switches on next
   session/bootstrap, old rows preserved and restored on move back, direct API
   attempt to write unassigned course rejected, two students in different
   classes isolated, teacher dashboard displays/filters both editions.
6. **Rollback**: feature flag/config to keep session course enforcement off
   until tested; schema additions are additive and old code ignores them.
   Restore DB from backup only with explicit operator approval if data repair
   is needed; no destructive migration is proposed.

## 7. Security, privacy and invariants

- Student cannot choose/forge course: server resolves from active enrolment
  and rejects mismatched `/api/sync`/`/api/lesson` course values; teacher
  endpoints keep existing teacher auth and same-origin POST checks.
- One active enrolment per student enforced by partial unique index and
  transaction; enrolment changes recorded in history rows with `assigned_at`,
  `ended_at`, `assigned_by`.
- Edition paths come only from server allowlist; never from client input.
- Existing student passwords/sessions/CSRF/password-change policy and
  per-course data validation prefixes are reused unchanged.
- Existing students/lessons for English remain under `cantonese-foundations`;
  no production English content or data is modified by this proposal.
- No separate account server, no student language selector, no per-language
  login silo.

## 8. Decisions requested from the operator before implementation

1. Confirm the one-active-class-per-student rule and that an unmapped/signed-in
   student sees an explanatory account message rather than a default edition
   (with existing active students backfilled to a default English class).
2. Confirm class `course_id` is immutable after creation (move students to a
   new class to change edition) and archived classes cannot receive active
   students.
3. Confirm the edition allowlist mapping and the exact production edition path
   for Mandarin when cloud sync is enabled (the current preview path is
   `/experimental/mandarin-01/`; a production-like path can be chosen in a
   separate release proposal).
4. Confirm that `/api/sync`/`/api/lesson` should reject mismatched course
   requests with 403 rather than silently coercing them.
5. Approve the phased implementation/backup plan in §6; no DB, accounts or
   production implementation will begin before this approval.
