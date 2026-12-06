# ACCT-R4 — simplified budgets for Glon Languages student progress

> **Imported record (2026-12-07).** DeepSeek's ACCT-R4 report, written on its
> provisional runtime (VPS commits 3c5469d..95e4383). The application,
> integration files and acceptance test were incorporated into
> design/gpk-2-acct-r on the canonical runtime instead: ACCT-R R2
> `--http-bridge` (df73bbf3) and R3 `--http-root` (73d43bae), the existing
> `server` profile and the default 32 transport workers. The provisional
> pre-response bridge, `http/response-ready`, its `--http-root` handler and the
> `vps-32m` profile described below were **not** imported and are superseded.
> Results on the canonical runtime: GLON-ARCHITECTURE-MEMORY.md (ACCT-R R2/R3)
> and `make acct-r4-test`.


Status: **superseded by the implemented ACCT-R4 results** in
`docs/design/ACCT-R4-RESULTS.md`.  This document records the simplified
budget reassessment that preceded implementation.

Baseline: `design/gpk-2-acct-r` at `8cadf512`.

This revision replaces the earlier comprehensive-analytics assumption. The
scope is now deliberately small:

1. individual student login with secure authentication;
2. started/completed status for each lesson;
3. current position within each lesson;
4. the existing spaced-repetition state persisted as JSON in SQLite;
5. restore that state on another device;
6. a teacher view of each student's lesson completion.

There is no attempt log, exercise table, per-question analytics, class
management, reporting pipeline or LMS breadth. Cantonese content remains the
priority.

---

## 1. Reuse the existing learner model

The existing browser model in `web/student/learner.js` already contains what
is needed:

```text
profile
  id, name, created, prefs
  courses[]                    one or more enrolled courses
    courseId, enrolled
    lessonProgress{}           lessonId -> {started, completed, lastSlide, best, ...}
  items{}                      itemKey -> {reading, listening, recall, character}
                               each modality: {interval, ease100, reps, due, lapses, history[]}
  history[]                    review log
```

`lessonProgress` supplies started/completed and `lastSlide`. `items` is the
spaced-repetition state and must not be redesigned. `prefs` and `history`
complete the existing profile.

The server should treat the JSON as opaque data. It should not parse or
reimplement the scheduler. The existing client model, `Learner.review`,
`dueItems`, export and import remain the authority.

---

## 2. Minimal schema

No exercise table and no attempt table. Five small tables are enough:

```sql
students(
  id INTEGER PRIMARY KEY,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  display_name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  created_at INTEGER NOT NULL,
  password_algo TEXT NOT NULL,
  salt TEXT NOT NULL,
  hash TEXT NOT NULL,
  n INTEGER NOT NULL,
  r INTEGER NOT NULL,
  p INTEGER NOT NULL
);

sessions(
  id INTEGER PRIMARY KEY,
  student_id INTEGER NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  csrf_token TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  revoked_at INTEGER
);

student_lessons(
  student_id INTEGER NOT NULL,
  course_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  started INTEGER NOT NULL DEFAULT 0,
  completed INTEGER NOT NULL DEFAULT 0,
  last_slide INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL,
  PRIMARY KEY (student_id, course_id, lesson_id)
);

student_srs(
  student_id INTEGER NOT NULL,
  course_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  modality TEXT NOT NULL,
  state_json TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  PRIMARY KEY (student_id, course_id, lesson_id, modality)
);

student_meta(
  student_id INTEGER PRIMARY KEY,
  prefs_json TEXT,
  legacy_json TEXT,
  updated_at INTEGER NOT NULL
);
```

Notes:

- `student_lessons` is the only table the teacher reads. It contains no SRS
  state and no answer history.
- `student_srs` is the existing spaced-repetition state, stored as JSON. It is
  split by lesson and modality only to stay below the SQLite value limit. This
  is a storage adapter, not a scheduler change.
- `student_meta` keeps small profile-level fields (`prefs`,
  `legacyReviewItems`). Global review history can be stored per lesson with the
  item states, or retained in a bounded `student_meta` field if required.
- Teacher authentication can stay on the existing Caddy teacher basic-auth
  route (`/classroom/*` or `/author/*`). That avoids adding a second role and
  teacher session system to Glon in the first version.
- Student authentication is application-level: scrypt password verifier,
  random session token stored only as a SHA-256 hash, HttpOnly/Secure/
  SameSite=Lax cookie, CSRF token for writes, and a minimal login throttle.
  `sec.glon` supplies primitives, not policy.

The minimum API surface is small:

```text
POST /api/student/login
POST /api/student/logout
GET  /api/student/session
GET  /api/student/progress        lesson status summary
GET  /api/student/lesson?id=...   one lesson's SRS JSON
PUT  /api/student/lesson          save status / position / SRS JSON
GET  /api/teacher/progress        one row per student (Caddy teacher auth)
```

No endpoint returns another student's progress to a student. The teacher
endpoint returns only `username`, `display_name`, `started`, `completed`,
`last_slide` and `updated_at`, or a per-student lesson list after a second
query. It never returns SRS JSON.

---

## 3. Teacher query

The teacher view is a single indexed aggregate, not analytics:

```sql
SELECT s.id, s.username, s.display_name,
       SUM(CASE WHEN l.started   THEN 1 ELSE 0 END) AS started,
       SUM(CASE WHEN l.completed THEN 1 ELSE 0 END) AS completed,
       MAX(l.updated_at) AS last_updated
FROM students s
LEFT JOIN student_lessons l ON l.student_id = s.id
WHERE s.status = 'active'
GROUP BY s.id
ORDER BY s.username;
```

For one student, the detail is:

```sql
SELECT lesson_id, started, completed, last_slide, updated_at
FROM student_lessons
WHERE student_id = ?
ORDER BY lesson_id;
```

The current curriculum has 107 lessons. For 30 students that is at most about
3,210 lesson rows; for 200 students, about 21,400 rows. This is negligible
compared with an attempt log.

---

## 4. Measured library budget for the simplified stack

**[M]** Measured with the existing C4 budget probe on `8cadf512`, serially,
in a scratch source copy under `/var/tmp`.

Simplified capability stack: `http sec sqlite loop`. No `file`, no `json`
library, no `web` library. `--http-root` still serves the existing static
client. The JSON stored in SQLite is opaque text; Glon does not parse it.

| Profile | Code free / limit | Loader | Globals | Symbols | Sites |
|---|---:|---:|---:|---:|---:|
| `server` | **1,882 / 17,152** | 7,768 / 500,000 | 121 / 512 | 235 / 1,024 | 64 / 640 |
| `server-https` | **4,954 / 20,224** | 7,768 / 500,000 | 121 / 512 | 235 / 2,048 | 64 / 1,024 |
| `general` | **2,906 / 18,176** | 9,304 / 200,000 | 121 / 1,024 | 235 / 2,048 | 64 / 1,024 |

Adding the optional `web` helper library on `server` measured:

| Profile / stack | Code free | Loader | Globals | Symbols | Sites |
|---|---:|---:|---:|---:|---:|
| `server`, `http sec sqlite loop` + `web` | 1,882 / 17,152 | 10,441 / 500,000 | 149 / 512 | 286 / 1,024 | 74 / 640 |

`web` adds no code but costs 2,673 loader, 28 globals, 51 symbols and 10 sites.
It is only worth loading if the server itself escapes HTML or parses form data.
If the teacher and student pages remain client-side JavaScript, omit it.

Do **not** add `json.glon` merely to store the learner blob. It costs about
1,214 code cells and 53 sites. That would take `server` from 1,882 to about
668 free code cells — back to the earlier, unnecessarily tight position.
Build the few small API responses with string concatenation, or reuse the
existing manual JSON formatting pattern.

### 4.1 What changed from the earlier comprehensive estimate

The earlier candidate stack (`file http sec sqlite loop` + `json web`) left
only **668 code cells** and **451 sites** on `server`. That budget included a
JSON parser and a comprehensive feature set. The simplified stack removes the
JSON parser and the extra libraries and leaves **1,882 code cells** and
**576 sites**.

That is the substantial saving. The app still needs its own functions, but the
library ceiling is now much less likely to be the blocker.

### 4.2 Application code estimate

This is **[A] an estimate**, not a measurement:

| Item | Estimated code cells | Estimated sites |
|---|---:|---:|
| password/session/login | 200–400 | 15–30 |
| lesson status and position | 80–200 | 8–20 |
| per-lesson SRS JSON load/save | 60–150 | 5–15 |
| teacher progress query | 40–120 | 5–12 |
| routing, validation, small JSON/text replies | 100–250 | 10–25 |
| **total** | **about 350–900** | **about 30–80** |

The `server` profile's 1,882 free code cells and 576 free sites leave
reasonable room for that estimate. A measured prototype is still required
before treating `server` as sufficient. If the prototype approaches or exceeds
roughly 1,400–1,600 code cells, move the decision to `server-https` or
`general` rather than squeezing the profile.

If `task.glon` becomes mandatory for R2-style waiting, the calculation changes:
`task` costs about 2,276 code cells and only `server-https` currently fits.

---

## 5. Storage and memory implications

### 5.1 The 64 KiB SQLite value limit is the real constraint

`glon_sqlite` limits a value/row to 64 KiB. A whole-course SRS JSON blob will
exceed that for a fully used course. Generated estimates from the existing
state shape:

| Items per lesson | Reviews per modality | JSON per lesson | Whole 107-lesson course |
|---:|---:|---:|---:|
| 10 | 3 | ~7 KB | ~0.75 MB |
| 20 | 3 | ~14.6 KB | ~1.5 MB |
| 20 | 8 | ~26 KB | ~2.7 MB |
| 20 | 20 | ~54 KB | ~5.5 MB |
| 30 | 20 | ~81 KB | ~8.3 MB |

These are **[A] generated from the current item/history shape**, not real
student data. They show why one row per student is unsafe and why one row per
lesson can also eventually cross 64 KiB.

Recommended storage: one JSON value per `(student, course, lesson, modality)`.
That keeps normal values well below the limit. If a modality's history still
grows too large, split that JSON into bounded chunks or archive old history;
do not change the scheduling semantics.

For 30 students and 107 fully completed lessons at the 20-item/3-review size,
the SRS data alone is roughly 47 MB. At 8 reviews it is roughly 84 MB. For 200
students those figures become roughly 310 MB and 560 MB. These are disk
figures, not managed-heap figures. Actual storage depends on how many lessons
each student completes and how much history is retained.

### 5.2 Managed heap and RSS

- `server` has a 1,048,576-cell managed heap, about 8 MiB of cells. A single
  lesson/modality JSON chunk is normally tens of KiB; the HTTP body and row
  buffers fit comfortably.
- Set `--http-max-body` high enough for one chunk plus overhead, not for a
  whole-course blob. A 64 KiB cap is a reasonable starting point; verify it.
- `--host-bridge native` is required for values of 512 bytes or more. SRS
  chunks will exceed that, so the candidate build must use it.
- The measured scrypt cost is about **63 ms** and **16.5 MiB** peak RSS per
  login with the existing W5.7 parameters (`N=16384`, `r=8`, `p=1`). This is
  host memory, not Glon heap.
- The `server` profile's `M[]` BSS alone is about 8.4 MiB; SQLite connection
  cache and OpenSSL add more. Measure total RSS rather than estimating it from
  the heap.
- Loader use is only 7,768 of 500,000 without `web`; application source will
  add a few thousand cells at most. Loader is not expected to bind.

### 5.3 Write cost

The existing client saves progress on slide changes. A SQLite autocommit write
per slide can be expensive: the surrogate measurement on this host was about
100 ms with default journal/FULL, versus about 0.04 ms median with WAL/NORMAL.
The implementation should either use WAL/NORMAL with an explicit durability
decision, or debounce slide-position writes (for example, save on lesson close
and every few seconds). SRS state can be saved on lesson completion or review
rating, not on every screen render.

---

## 6. Is `server` sufficient now?

**Likely yes for the simplified application, subject to a prototype
measurement.**

- The simplified library stack leaves **1,882 code cells**, **576 sites**,
  **277 globals** and **789 symbols** on `server`.
- The estimated application is about **350–900 code cells** and **30–80
  sites**, so there is plausible headroom.
- This is a large improvement over the comprehensive-assumption stack, which
  left only 668 code cells.
- `server-https` remains the fallback if the app is larger than expected or if
  `task` is required. `general` remains the fallback when globals or return
  stack matter more than the last 2,000 code cells.

The profile decision should be made from a measured prototype, not from the
estimate table alone.

---

## 7. Focused measurement plan

1. **Build a scratch prototype** in `/var/tmp` only, with the six routes above.
   Reuse `learner.js`; replace its localStorage load/save with the API, not the
   SRS model.
2. **Measure the library chain and the app** with the C4 budget probe on
   `server`, `server-https` and `general`. Report code, loader, globals,
   symbols and sites after startup and after login/save/teacher paths.
3. **Build one serial candidate** with
   `MODULES=http,sec,sqlite,loop` and `--host-bridge native`. This requires
   `libsqlite3-dev`; it is absent in this environment, so install it only in
   the approved measurement environment, not on the production service.
4. **Run a synthetic scenario** with 30 students, 107 lessons, partial and full
   completion, and representative review histories. Measure login (scrypt),
   lesson save, cross-device restore and teacher summary.
5. **Measure** peak RSS, `--gc-report`, SQLite database size, page count,
   per-chunk JSON size, WAL/NORMAL versus default durability, and teacher query
   latency. Verify no JSON chunk approaches 64 KiB.
6. **Record R2 as a prerequisite.** Until R2 allows an HTTP handler to wait for
   `sec`/`sqlite` replies, measure the same logic offline and do not deploy the
   account service.

---

## 8. What not to build

- No `attempts` table.
- No `exercises` table.
- No per-question scoring, streaks, dashboards, charts or cohort analytics.
- No class/enrollment/assignment subsystem unless a later requirement forces
  it.
- No server-side spaced-repetition scheduler.
- No full-course JSON blob in one SQLite row.
- No `json.glon` dependency just to store or restore the learner blob.
- No change to the existing review interval/ease logic.

The smallest correct system is: accounts and sessions, one lesson-status row per
student/lesson, one opaque SRS JSON value per student/lesson/modality, and one
teacher aggregate query.
