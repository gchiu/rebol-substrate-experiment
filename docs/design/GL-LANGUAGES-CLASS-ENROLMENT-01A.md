# GL-LANGUAGES-CLASS-ENROLMENT-01A — supplementary course access and preview isolation hardening

Date: 2026-12-16
Branch: `class-enrolment-01`
Status: **isolated Pilot-12 candidate extended; acceptance-ready. No
production deployment, live database change, runtime change, new S1 primitive
or Mandarin curriculum expansion.**

Parent milestone: `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md` (Pilot-12
class/course-edition enrolment foundation). Same isolated candidate/build
`20261216-srs9-pilot-12` (not yet accepted/deployed; overlay files/SHA256SUMS
updated). Evidence: `docs/design/class-enrolment-01/evidence/`.
Final acceptance preparation (dependency removal, retained fixtures, explicit
isolation references, wording fix, tutorial password requirement and
revoked-read rollback hardening) is recorded in
`docs/design/GL-LANGUAGES-PILOT12-FINAL-ACCEPTANCE-PREP.md`; current suites
report 70 rollback rehearsal, 19 isolation, 33 pre-acceptance and 201 Mandarin
browser checks.

## 1. Requirement and smallest additive design

A native Mandarin-speaking student remains in the primary English-language
intermediate Cantonese class while privately studying the Mandarin-instruction
Cantonese course. The model therefore keeps **one student account and one
active primary classroom enrolment** and adds only one additive table:

```sql
CREATE TABLE supplementary_course_access(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER NOT NULL REFERENCES students(id),
  course_id TEXT NOT NULL REFERENCES course_editions(course_id),
  status TEXT NOT NULL CHECK(status IN ('active','revoked')),
  granted_at INTEGER NOT NULL,
  revoked_at INTEGER,
  granted_by TEXT NOT NULL DEFAULT 'teacher',
  revoked_by TEXT,
  CHECK ((status='active' AND revoked_at IS NULL)
      OR (status='revoked' AND revoked_at IS NOT NULL))
);
CREATE INDEX supplementary_access_student
  ON supplementary_course_access(student_id,status);
CREATE UNIQUE INDEX supplementary_access_one_active
  ON supplementary_course_access(student_id,course_id)
  WHERE status='active';
```

- Rows are history: revoke updates the active row to `revoked` with
  `revoked_at/revoked_by`; a later grant inserts a new active row. No rows or
  `student_lessons` progress are deleted.
- The partial unique index prevents duplicate active grants per student/course.
- No primary-class table/schema change; `class_enrolments` remains one active
  primary class per student. No migration/backfill is needed: existing primary
  enrolments remain the initial authorisation set.

## 2. Server API and authorisation

- **Session response:** `/api/session` keeps `enrolment` (primary) unchanged
  and adds `supplementaryCourses: [{courseId, courseTitle, editionPath,
  grantId}]` for active supplementary grants. Unauthenticated response includes
  `"supplementaryCourses":[]`.
- **Course authorisation:** every `/api/sync` and `/api/lesson` request
  revalidates against the union of the active primary class course and active
  supplementary grants. `student_lessons`/SRS remain keyed by
  `(student_id, course_id, lesson_id)` so progress and SRS stay separate per
  course.
- **Writes:** `PUT /api/lesson` still requires explicit `course`;
  omitted/invalid/mismatched course returns 403 `course required` / `course
  not assigned`; no authorised course returns 403 `no class assigned`.
  Omitted `GET /api/sync` reads primary only (never guesses between courses);
  supplementary-only students must pass explicit course.
- **Revocation:** revoked supplementary access immediately fails `sync` and
  `lesson` for that course with 403 `course not assigned`; historical rows stay
  in DB. Regrant creates a new active row and exposes prior progress/SRS again.
- **Teacher API:** `POST /api/teacher/supplementary` (existing teacher
  header/origin auth) with `action=grant&username=…&course_id=…` or
  `action=revoke&grant_id=…` / `revoke&username=…&course_id=…`.
  `GET /api/teacher/students` includes active `supplementary` array per
  student; teacher progress `?course=…` already exposes historical per-course
  progress. Grant/revoke do not alter class membership or primary enrolment.
- **Password/P1–P7:** existing password transactions, reset/forced change,
  CSRF/rate limit/session and privacy storage fences are unchanged; tests show
  temporary-password reset/forced change preserves supplementary grants.

## 3. Student presentation and per-course client behaviour

`integrations/glon-languages/student/cloud.js`:

- Authorised courses = primary + active supplementary grants.
- **Students with one authorised course retain the existing simple
  experience** (single class/course info line, no supplementary list, no
  selector). With more than one authorised course, the cloud panel lists the
  primary class course and teacher-authorised supplementary self-study courses
  with links to their edition paths; this is navigation, not a language/course
  selector. Mismatch/unassigned panels use the same authorised-course
  presentation and explanatory wording; app.js locked panel updated for the
  supplementary list.
- Current page course (`window.__GLON_COURSE_ID`) is synchronised only if it
  is in the authorised set; otherwise the page is locked with edition
  explanation and no progress shown. A supplementary edition page (e.g.
  eventual `/courses/mandarin/`) syncs its own course while primary remains the
  English class.
- Pending uploads remain course-prefixed; each device/course has separate
  pending keys and local profile course rows. Offline last-account records now
  store primary + supplementary context for offline unlock.
- Revoking supplementary access while a supplementary page/device is locked
  preserves unsynchronised pending keys and local progress under that course;
  regranting restores previous server progress and uploads the preserved
  pending queue into the supplementary course only. Primary progress is never
  merged or relabelled.

`integrations/glon-languages/classroom/progress.html`:

- Manage students table adds a **Supplementary self-study** column showing
  active grants with Revoke buttons, an edition allowlist select and Grant
  access button; primary class/edition remains shown separately.
- Progress table shows Active class and Progress course (selected historical
  course edition when using course-history filter), preserving class-specific
  and historical per-course views.
- Existing create/edit/reset/disable/backup controls retained.

## 4. Rollback safeguards including read-side restrictions

`docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh`
extended:

- Refuses rollback by default when active non-default primary enrolments exist
  (existing `--allow-active-nonenglish`) **and** when any
  `supplementary_course_access` rows (active or historical) or any progress
  rows outside active primary/supplementary authorisation exist. The latter
  require explicit `--allow-supplementary`; the refusal explains Pilot-11's
  `/api/sync?course=` lacks read-side course enforcement.
- On explicit forced rollback, revokes sessions for affected primary/supplementary
  students and installs `student_lessons` INSERT/UPDATE guards admitting a
  matching ACTIVE primary enrolment OR ACTIVE supplementary grant, so Pilot-11
  cannot write unassigned courses. Re-deploy drops guards and restores HTTP 403
  read and write enforcement.
- The read-side limitation under an explicitly forced override is documented,
  not silent: normal rollback is blocked while supplementary/historical/off
  primary access exists, preserving read restrictions.

## 5. Preview isolation rule and automated checks

New standing rule:
`docs/design/GL-LANGUAGES-PREVIEW-ISOLATION-RULE.md` (also added to
`AGENTS.md`):

> **Share immutable assets only. Mutable application scripts, configuration
> files and databases must have independent inodes before modification.**

- `scripts/glon_mutable_isolation.py check|ensure ROOT --compare OTHER...`
  classifies immutable assets (`audio/`, `fonts/`, `characters/`, `libs/`, and
  binary media/font/wasm extensions) vs mutable files (HTML/JS/CSS/JSON/
  webmanifest/glon/configuration/DB/unknown); requires mutable regular files
  with `st_nlink == 1`, no shared inode with comparison trees, rejects mutable
  symlinks; `ensure` unlinks/copies shared mutable files via atomic temp+replace
  and leaves immutable asset hardlinks intact.
- `deploy-class-enrolment-01.sh` now runs `ensure` on the new web tree before
  any build-string edit, `check` after edits, and asserts the installed app has
  `nlink == 1`.
- Review of existing deployment/preview scripts recorded in the rule doc:
  historical Pilot-11 deploy relies on `cp -al`/`sed -i` (future deploys use
  the hardened script); `install-staging.sh` and
  `deploy-educational-preview.sh` use independent `cp -a`; Mandarin builder
  builds a fresh staging tree with read-only symlinks and writes local scripts;
  prepare-Caddy scripts should use fresh output paths; the new preview was
  built with `ensure` before replacement and `check` before service start.
- Tests: `tests/class-enrolment-01/isolation_check.py` includes synthetic
  hardlink/symlink/DB checks and real preview checks (14 checks). Live staging
  baseline hashes were not changed; no live files/DB were edited during 01A.

## 6. Verification results

| Suite | Result | Evidence |
|---|---|---|
| Supplementary API acceptance (grant/revoke/history/restart, union auth, explicit writes, concurrent two-device separate progress, primary preserve, revocation/read-write 403, regrant restore, constraints, failure injection, password regressions) | **72/72 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_ACCEPT_OK` | `supplementary.txt` |
| Supplemental browser acceptance (teacher UI grant/revoke, primary+supplementary presentation, no selector, simple one-course view, two-device separate courses/pending, offline pending revocation/regrant restore, historical progress) | **31/31 PASS**, `CLASS_ENROLMENT_SUPPLEMENTARY_BROWSER_OK` | `supplementary-browser.txt` |
| Parent class-enrolment acceptance | **124/124 PASS**, `CLASS_ENROLMENT_ACCEPT_OK` | `acceptance.txt` |
| Extended deploy/rollback rehearsal (includes supplementary/read-side refusal, forced guards, re-deploy) | **62/62 PASS**, `CLASS_ENROLMENT_ROLLBACK_REHEARSAL_OK` | `rollback-rehearsal.txt` |
| Isolation checks | **14/14 PASS**, `CLASS_ENROLMENT_ISOLATION_OK`; real preview `problems: []`, 418 mutable, 4030 shared immutable | `isolation.txt`, `isolation-preview.json` |
| Parent browser acceptance | **49 PASS**, `CLASS_ENROLMENT_BROWSER_OK` | `browser.txt` |
| Shared-device privacy P1–P7 | **26/26 PASS**, `CLASS_ENROLMENT_PRIVACY_OK` | `privacy.txt` |
| Pilot-11 API regression | **72/72 PASS**, `ACCOUNT_MANAGEMENT_API_OK` | `pilot11-acceptance.txt` |
| Pilot-11 atomicity/CAS resilience | **89/89 PASS**, `ACCOUNT_MANAGEMENT_RESILIENCE_OK` | `pilot11-resilience.txt` |
| Pilot-11 browser regression | `ACCOUNT_MANAGEMENT_UI_OK` | `pilot11-browser.txt` |
| Deploy preflight dry run | preflight ok, dry run nothing changed | `deploy-preflight.txt` |
| Frozen S1 | OK unchanged | `frozen-s1.txt` |

Key supplemental test details:

- Concurrent two-device API writes to English primary + Mandarin supplementary
  both return 200 with separate rows/SRS; browser separate devices sync each
  course and pending queues remain per-course.
- Revoking supplementary access updates grant history (`revoked` + timestamp),
  preserves progress rows, returns 403 on both sync and write for that course,
  leaves primary course working, and leaves primary class enrolment row
  byte-identical. Regrant exposes previous progress and uploads preserved
  offline pending; old revoked row remains.
- Direct SQLite FK/CHECK/unique constraints verified; injected insert/update
  failures leave rows unchanged and no open transaction.
- P1–P7 privacy and Pilot-11 password management/temporary-password protections
  all pass.

## 7. Isolated preview, storage and service state

- `/var/tmp/glon-class-enrolment-01-preview` loopback backend `9498` / test
  Caddy `9499`; clean synthetic DB reset after tests: 5 active / 234 quarantined
  students, 1 default class, 5 active primary migration enrolments,
  0 supplementary grants, 0 rollback triggers; `supplementary_course_access`
  table present.
- Preview mutable isolation: 418 mutable files independent, 4030 immutable
  assets shared via hardlinks, 0 problems. DB copied via SQLite backup to an
  independent inode.
- Storage after isolation hardening: old preview 318,068 KiB; new preview
  incremental **13,380 KiB (~13.1 MiB)** in combined `du` (the increase from
  ~2.9 MiB is mainly the independent copies of 399 mutable files required by
  the rule; immutable assets remain shared). New repo additions:
  `docs/design/class-enrolment-01` ~448 KiB, `tests/class-enrolment-01`
  ~176 KiB, `scripts/glon_mutable_isolation.py` ~8 KiB. Well below 50 MB.
- `/` 25G/40G (65%), `/tmp` 209M/987M (22%). No live deployment, live DB
  mutation, runtime/S1 change, Mandarin curriculum expansion or old artefact
  deletion.

## 8. Independent acceptance readiness / limits

- Ready for independent acceptance of Pilot-12 including supplementary access
  and isolation hardening.
- Mandarin cloud static shell at `/courses/mandarin/` is delivered
  subsequently by `docs/design/GL-LANGUAGES-MANDARIN-03.md` (real four-lesson
  edition under the same account/sync service, localized Simplified-Chinese
  account UI, integrated browser acceptance and rollback read safeguards); the
  pilot-12 candidate/preview now serves the actual edition. No beginner
  curriculum was expanded.
- Forced Pilot-11 rollback with `--allow-supplementary` explicitly
  acknowledges the read-side limitation of Pilot-11; normal rollback refuses
  whenever supplementary/off-primary access data exists.

## 9. Reproduce

```sh
make class-enrolment-01-test
# browser suites with isolated preview 9498/9499 running:
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
CLASS_PREVIEW_BASE=https://127.0.0.1:9499 \
CLASS_PREVIEW_TEACHER_FILE=/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt \
node tests/class-enrolment-01/supplementary_browser.js
# also browser.js and privacy.js with the same environment
```
