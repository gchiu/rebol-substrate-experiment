# TEACHER-UI-01 — proposed additive teacher list/progress API changes

Date: 2026-12-17 (corrected 2026-12-18 after independent acceptance)
Branch: `teacher-ui-01` (baseline `b27f422`, accepted Pilot-12)
Candidate app: `docs/design/teacher-ui-01/candidate/app9457.glon`
Status: **proposed/additive, pending separate review**; not deployed to
production or the accepted Pilot-12 candidate.

No database schema migration is introduced. No existing endpoint, request
field, response field, authorisation check or individual management operation
is removed or renamed. All changes are confined to the two read-only teacher
listing endpoints:

- `GET /api/teacher/students`
- `GET /api/teacher/progress`

The existing internal teacher boundary is unchanged: requests still require
the trusted `X-Glon-Teacher: 1` edge header (injected by the operator/reverse
proxy); foreign `Origin` and unauthorised POSTs retain their existing 403
behaviour. No route accepts bulk account modification.

## 1. `GET /api/teacher/students`

### New optional query parameters

| Parameter | Accepted values | Default | Notes |
|---|---|---|---|
| `q` | UTF-8 string, 1–96 bytes, or empty/omitted | `""` | Case-insensitive literal substring match against `username` or `display_name`. Bound as a SQLite text parameter (`?3`); `%`, `_`, `!` are escaped for `LIKE ... ESCAPE '!'`, while apostrophes are passed literally (no SQL string interpolation). Embedded NUL bytes (0x00), non-UTF-8 or overlong values return 400. |
| `course_id` | valid existing course-edition id (up to 96 bytes), or empty/omitted | `""` | Filters by the student's active primary class course. Malformed/unknown-shaped values are rejected (unknown well-formed id yields an empty 200 result). |
| `sort` | `username`, `display_name`, `status`, `class`, `course`, `supplementary` | `username` | Existing legacy ordering was username ascending; omitted `sort` preserves it. |
| `order` | `asc`, `desc` | `asc` | Applied to `sort`; tie-breaker is `s.id ASC`. |
| `page` | decimal integer >= 1, at most 15 digits | `1` | Zero, negative, non-numeric, >15 digits (overflow-risk) or otherwise invalid values return 400. |
| `per_page` | decimal integer 1..500, at most 15 digits | `500` | Zero, negative, non-numeric, >15 digits, >500 or otherwise invalid values return 400. The new UI always sends an explicit `25`, `50` or `100`. |

Existing parameters `status` (`active` default, `inactive`, `all`) and
`class_id` (numeric, or `none` for unassigned) are unchanged.

### Additive response fields

The existing fields remain present with their existing meanings:
`filter`, `total`, `active`, `students` (array of student records containing
`id`, `username`, `display_name`, `status`, `class_id`, `class_name`,
`course_id`, `course_title`, `edition_path`, `supplementary`).

New top-level fields are added:

| Field | Meaning |
|---|---|
| `q` | Effective search string (`""` when omitted). |
| `course_id` | Effective course filter (`""` when omitted). |
| `sort` | Effective sort key. |
| `order` | Effective order (`asc`/`desc`). |
| `page` | Effective 1-based page. |
| `per_page` | Effective page size. |
| `matched` | Number of students matching the current `status`, `class_id`, `q` and `course_id` filters, independent of `page`/`per_page`. |
| `pages` | `ceil(matched / per_page)`, or `0` when `matched == 0`. |

Legacy callers that omit all new parameters continue to receive the legacy
fields; on populations small enough for the legacy response body, the legacy
active/student data is retained. `matched` and `pages` are additive so the new
UI can render accurate pagination.

### Error contract

Invalid values for `status`, `class_id`, `q`, `course_id`, `sort`, `order`,
`page` or `per_page` return HTTP `400` with the existing JSON error shape
(`{"error": "..."}`). Invalid `class_id` keeps the legacy 400 message
`valid class_id required`; other invalid list parameters use
`invalid q, course_id, sort, order, page or per_page`.

No SQL is constructed from unvalidated `sort`/`order` values. The validated
`status`, `class_id`, bound search pattern and bound `course_id` are all passed
through the existing `app/db-bind` helper as SQLite parameters (`?1`–`?4`);
the search text is never interpolated into SQL and embedded NUL bytes are
rejected before binding.

## 2. `GET /api/teacher/progress`

### New optional query parameters

`q` (same 1–96 byte literal search over `username`/`display_name`, bound as
SQLite parameter `?3`, embedded NUL/non-UTF-8/overlong rejected with 400),
`page` (same decimal integer >= 1, at most 15 digits) and `per_page` (same
decimal integer 1..500, at most 15 digits) are added. Existing `class_id` and
`course` parameters keep their existing meanings and validation; the course
and `class_id` values are also bound through `app/db-bind`.

### Additive response fields

Existing `students` array fields are unchanged (`id`, `username`,
`display_name`, `started`, `completed`, `last_updated`, `class_id`,
`class_name`, `course_id`, `course_title`, `edition_path`). New top-level
fields: `matched`, `page`, `per_page`, `pages`, matching the list endpoint
semantics.

## 3. Compatibility and implementation notes for reviewers

- **Additive only:** no existing parameter name is reused with a different
  meaning; no existing field is removed or retyped; no write path changes.
- **No migration:** only SELECT queries are changed. Schema, indexes and
  existing tables are untouched.
- **Binding and injection safety:** list queries bind `status`, `class_id`,
  the escaped `q` pattern and `course_id` (`?1`–`?4`) using the existing
  `app/db-bind` helper; progress queries bind `course`, `class_id` and the
  escaped `q` pattern (`?1`–`?3`). No SQLite module or runtime change was made.
- **Performance implementation:** the two endpoints keep one result row per
  student; each row's JSON object is produced by SQLite `json_object(...)` and
  the HTTP response is composed as a nested block of per-row strings (the host
  flattens it once into the bounded transport buffer). This avoids quadratic
  Glon string concatenation and avoids the SQLite single-row reply cap
  (`GLON_SQLITE_REPLY_MAX` 16 KiB, `glon_sqlite.h`). The 100-row list page at
  N=1000 dropped from ~4.2 s to ~0.13 s median in the isolated benchmark.
- **App resource constraint:** independent acceptance measured only 3 function
  sites free of the `server` profile's 640-site table (637/640 in both baseline
  and candidate; adding 4+ `func` literals fails load with `site_table_full`).
  This correction reuses the existing `app/db-bind` helper and reduces `func`
  literals in the app from 560 to 557 (net −3), without raising runtime
  limits. Future edits must preserve the 16-locals-per-function and 511-cell
  block limits and re-measure app parse/load. The capacity issue is recorded
  in `GLON-ARCHITECTURE-MEMORY.md` for separate architectural investigation.
- **Known legacy limit:** the no-parameter student list still requests up to
  500 rows. Large classrooms (hundreds of active students) can exceed the
  host's 64 KiB response cap or the response nesting limit; this is a
  pre-existing scale limitation of the classic dashboard. The new UI never
  relies on that call: it always supplies explicit `per_page <= 100`, and the
  classic `/classroom/progress.html` fallback was verified at the Pilot-12
  (100-student synthetic) size.
- **Evidence:** `tests/teacher-ui-01/api_test.py` exercises legacy fields,
  additive fields, SQL-injection/malformed inputs, all sort modes, page-size
  choices, pagination boundaries, all existing individual admin operations,
  auth/Origin checks, backup and database preservation. The targeted
  corrections suite
  (`tests/teacher-ui-01/corrections_test.py` + browser coverage in
  `browser_test.js`) adds NUL rejection, 64-bit overflow/invalid pagination,
  literal `%`/`_`/`!`/apostrophe search with SQL injection, long Unicode mobile
  layout, and page-2 Manage targeting.
