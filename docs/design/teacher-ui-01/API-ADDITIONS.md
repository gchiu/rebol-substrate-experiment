# TEACHER-UI-01 — proposed additive teacher list/progress API changes

Date: 2026-12-17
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
| `q` | UTF-8 string, 1–96 bytes, or empty/omitted | `""` | Case-insensitive literal substring match against `username` or `display_name`. `%`, `_`, `!`, `'` are matched literally after escaping; non-UTF-8 or overlong values return 400. |
| `course_id` | valid existing course-edition id (up to 96 bytes), or empty/omitted | `""` | Filters by the student's active primary class course. Malformed/unknown-shaped values are rejected (unknown well-formed id yields an empty 200 result). |
| `sort` | `username`, `display_name`, `status`, `class`, `course`, `supplementary` | `username` | Existing legacy ordering was username ascending; omitted `sort` preserves it. |
| `order` | `asc`, `desc` | `asc` | Applied to `sort`; tie-breaker is `s.id ASC`. |
| `page` | integer >= 1 | `1` | Invalid/zero/negative/non-numeric values return 400. |
| `per_page` | integer 1..500 | `500` | Invalid/out-of-range values return 400. The new UI always sends an explicit `25`, `50` or `100`. |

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
(`{"error": "..."}`). No SQL is constructed from unvalidated `sort`/`order`
values; `q` is bound via SQLite parameters with a literal LIKE escape.

## 2. `GET /api/teacher/progress`

### New optional query parameters

`q` (same 1–96 byte literal search over `username`/`display_name`), `page`
(>=1), and `per_page` (1..500) are added. Existing `class_id` and `course`
parameters keep their existing meanings and validation.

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
- **Performance implementation:** the two endpoints keep one result row per
  student; each row's JSON object is produced by SQLite `json_object(...)` and
  the HTTP response is composed as a nested block of per-row strings (the host
  flattens it once into the bounded transport buffer). This avoids quadratic
  Glon string concatenation and avoids the SQLite single-row reply cap
  (`GLON_SQLITE_REPLY_MAX` 16 KiB, `glon_sqlite.h`). The 100-row list page at
  N=1000 dropped from ~4.2 s to ~0.13 s median in the isolated benchmark.
- **App resource constraint:** the candidate app already has 560 `func` sites
  (the `server` profile site cap is 640 but the app's current site table is
  effectively full at 560 with no headroom in this file layout); the additive
  logic reuses existing functions and does not add callbacks. Future edits must
  preserve the 16-locals-per-function and 511-cell block limits and re-measure
  app parse/load.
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
  auth/Origin checks, backup and database preservation (170 checks passed).
