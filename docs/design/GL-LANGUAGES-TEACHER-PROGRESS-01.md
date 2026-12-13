# GL-LANGUAGES-TEACHER-PROGRESS-01 — diagnosis

Date: 2026-12-14 (UTC 2026-12-13 23:35 failure). Diagnosis only: nothing in
the live service, database, runtime or accounts was changed.

## The failure

| | |
|---|---|
| Page | `https://learn.tungjung.nz/classroom/progress.html` |
| Endpoint | `GET /api/teacher/progress` (edge Caddy, then staging Caddy :9456, then Glon :9455) |
| Status | **503** after **10.02 s** |
| Body | 40 bytes, `text/plain`: `timed out waiting for the Glon evaluator` (`glon_http.c:683`, the bridge's 10 s wait) |
| Same moment | `GET /api/teacher/students` 200 after **10.31 s**, 18,720 bytes |
| Glon log | no error; the process did not restart |

The dashboard calls `r.json()` before checking `r.ok`, so the plain-text body
produced `Unexpected token 'i', "timed out w"... is not valid JSON`.

Live service: `/var/tmp/glon-srs9-runtime/glon-o2` (sha256 196288e4…) with
`app9457.glon`; database `private-card-accounts/accounts.db` (27 MB, WAL).

## Root cause

Glon evaluates one request at a time. The dashboard sends both requests at once.

1. **The student list is slow and scales with all accounts.**
   `/api/teacher/students` returns every account: 237 rows (5 active,
   224 archived, 8 quarantined). Each row costs one asynchronous
   `sqlite/step` round trip plus about 17 string concatenations onto a growing
   body, about 12 ms per row. Measured on an isolated copy (same binary, app
   and a read-only backup of the database, port 19455): **2.92–2.99 s** warm.
   The live log shows 3.0–4.0 s on 11–12 Dec.
2. **The progress request queues behind it.** Alone it takes 0.09 s (5 rows).
   Sent together with the list it took 3.1 s on the copy.
3. **Cold start on a memory-starved VPS amplified it past the limit.** The
   failure was the first teacher request after about 41 hours idle. The live
   Glon process had 15 MB of its 37 MB in swap. The VPS had 68 MB free and
   987 MB of swap in use. The list took 10.31 s, so the queued progress
   request passed the 10 s bridge wait and received the 503.

Not the cause:
- **SQL.** The progress query runs in 0.05–0.34 ms. Its plan is `SCAN s`,
  then `SEARCH l USING INDEX student_lessons_student`, then a temp B-tree for
  ORDER BY. The list query takes 12.5 ms in Python's sqlite3. Indexes on
  `student_lessons(student_id)` and the primary keys are adequate.
- **SQLite result limits.** Both queries have `LIMIT 500`; no row-size limit
  was approached (largest response 18.7 KB).
- **Archived accounts in the progress query.** It filters
  `s.status='active'`, so their 17,764 lesson rows are never read.
- **Managed heap.** The process RSS on the copy went from 11.9 MB to 22.1 MB
  over nine requests; there was no exhaustion and no halt. The runtime has no
  per-request managed-heap counter, so heap use was not measured directly.

Archived accounts are therefore the cost driver: 232 of the 237 rows the
dashboard loads on every visit, about 97% of the 3 s.

## Graham's upper-intermediate lesson

It is **not on the server**. The `graham` account (id 254, active) has no
`student_lessons` rows, and none of the five active accounts has any. The
database was last written on 2026-12-12 06:18 UTC. On 13 Dec the classroom
received no lesson saves at all: two `GET /api/session` and two
`POST /api/login` → **401** (22:37:04 and 22:37:08 UTC, from an address
other than the teacher session's). A lesson studied while signed out stays in
that browser and is not uploaded. Since pilot-08/09 a signed-out device's
progress is deliberately not transferred to an account on sign-in, so this
completion will probably not appear even after a successful sign-in. That
needs checking in Graham's browser.

## Proposed corrections (none applied)

Application only; no runtime change needed:

1. **Dashboard error handling** (`classroom/progress.html`): check `r.ok` and
   `Content-Type` before parsing; show "Server busy (HTTP 503), retry" with a
   Retry button; load the progress table first and the student list after it,
   not in parallel.
2. **Student list defaults to active accounts.** `?status=active` by default,
   with archived and quarantined behind the existing filter and fetched on
   demand, plus a count. Expected: about 0.1 s instead of 3 s.
3. Optionally build the JSON in one SQL statement (`json_group_array`) to
   remove the per-row round trip.

Operational: the VPS is short of memory (68 MB free, 1 GB swap used) and runs
several stale services (SRS6, FSI preview and candidate servers). Retiring
them is an owner decision under the worktree and disk-use policy.

Runtime (separate, needs approval): the bridge's 503 timeout body is plain
text on `/api/` routes, and the 10 s wait is not configurable per route.

Students' accounts and learning data were only read. Archived accounts were
not touched.

## Evidence left on the VPS

`/home/graham/.cache/agent-tmp/tprog.Vo2Y` (mode 700): isolated app copy and
**a backup copy of the live accounts database**, which includes password
hashes. The test server is stopped. The copy should be deleted; that needs
owner approval.
