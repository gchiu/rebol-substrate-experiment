# GL-LANGUAGES-TEACHER-UI-01 — Independent acceptance

**Verdict: ACCEPT** for a minimal application-only deployment, with no blockers.
Eight non-blocking findings are recorded below. N6 (3 function sites of headroom) needs attention before
the next feature is planned.

| | |
|---|---|
| Candidate | DeepSeek `teacher-ui-01` at `9869d40a6673038918de48c5fd437bf47119f9a7` (one commit on `b27f422`) |
| Candidate source | VPS bundle `tui.bundle`, sha256 `3aa07253…`, fetched as `deepseek/teacher-ui-01` |
| Baseline | Pilot-12 `b27f4222965abb369399510642c67c4e679c6fba`, live app sha256 `5f2f56bb8e844c15…` |
| Candidate app | `docs/design/teacher-ui-01/candidate/app9457.glon`, sha256 `09f4b2c4c7f6…` |
| Runtime | unchanged: `/var/tmp/glon-srs9-runtime/glon-o2` + `web.glon` (the live runtime), SQLite |
| Acceptor | Claude (independent of the implementer); tests in `tests/independent/glon-languages-acceptance/teacher-ui-01/` |
| Date | 2026-12-18 |

## 1. Isolation

- **Test stack.** All tests ran on one isolated stack, `~/.cache/agent-tmp/tuiacc.sYam` (457 MB), built with the existing `p12stack.sh`.
  - It has its own backend and Caddy edge on random loopback ports, and copies of the live app and web tree.
  - It used synthetic SQLite databases only.
- **Databases.** Each run installed a fresh copy of a seeded database. The seeded files (`dbs/n100.db`, `n500.db`, `n1000.db`, `worst.db`) were never written after seeding.
- **Browser access.** Browser tests reached the stack through an SSH tunnel to its edge.
  - The trusted preview URL `https://preview.canto.tungjung.nz/experimental/teacher-ui-01/classroom/teacher.html` returns 401 without credentials.
  - DeepSeek's record says its root Caddy route is still awaiting operator activation, so this acceptance did not use it.
- **Production was not touched.** Every request went to the isolated stack. Production state:
  - app sha256 `5f2f56bb…`, build `20261216-srs9-pilot-12`;
  - user service `glon-accounts-staging.service` active since 2026-12-17 06:00:16 UTC, PID 3873803, 0 restarts;
  - `/student/` returns 200 locally and on learn.tungjung.nz.
- **Genuine students.** A read-only digest of the five genuine students (247, 248, 249, 250, 254) matches the Pilot-12 record except for operator and student activity on 2026-12-17 18:31–18:40 UTC:
  - a teacher password reset for 254 at 18:31, the student's own password change at 18:33, and lessons at 18:33 and 18:40;
  - a supplementary grant to 248 at 18:34.
  - This test made none of these changes: production credentials were not used at any point.
- **Deployments.** No deployment, merge or deletion. The runtime, frozen S1 and the database engine are unchanged.

## 2. Code review (diff `b27f422..9869d40a`)

- **Scope.** The candidate adds 24 files (6,970 insertions, 0 deletions), all under `docs/design/teacher-ui-01/` and `tests/teacher-ui-01/`.
  - The deployable overlay is `candidate/app9457.glon`, `candidate/web/classroom/teacher.html` (new) and `candidate/web/classroom/progress.html`.
  - The `progress.html` change is a 6-line `APP_BASE` prefix so the page also works under a path prefix.
- **App changes.** They are confined to the two listing handlers: `GET /api/teacher/students` and `GET /api/teacher/progress`.
  - No write path, authentication, session, persistence, scheduler or schema code changed.
  - There is no migration.
  - No student page, tutorial, service worker or manifest changed.
- **`q` handling.** `q` (at most 96 bytes, valid UTF-8) is inserted into the SQL as a literal: `'` is doubled, and `!`, `%` and `_` are escaped with `ESCAPE '!'`.
  - The injection tests (§4) found nothing exploitable.
  - API-ADDITIONS.md line 68 says "`q` is bound via SQLite parameters", which is inaccurate (N3).
- **`course_id` handling** is concatenated only after `app/valid-course` (`[A-Za-z0-9_.-]`, at most 96 bytes), which is safe.
- **Size.** `func` literal count: 527 in both baseline and candidate. There is no `masm`/raw code, so code space is unchanged.

## 3. Results

| Suite | Result | Notes |
|---|---|---|
| COMPAT, N=100: 20 legacy requests, baseline vs candidate | **92 / 0** | Same status, same fields, same rows in the same order. Only additive fields. One error *message* text changed (N5). |
| FUNC: search, filter, sort, paging, management | **225 / 0** | Independent model of the list endpoint, all pages compared, no duplicates or omissions. |
| SEC: auth, CSRF, forged header, malformed input, injection | **104 / 2**, 1 finding | The 2 failures are N1 (NUL in `q` gives 500); the finding is N2 (integer wrap). |
| SCALE, N = 100 / 500 / 1000 | 119 / 3 | The 3 failures were a **test fault**: student saves reused lesson ids at version 0, which correctly returns 409. Replaced by LAT. |
| LAT + WORST: student latency during navigation; worst-case rows | **9 / 0** | |
| Function-site headroom (`tui_sites.py`) | 3 sites, both builds | `site_table_full` at +4 in baseline and candidate (N6). |
| Pilot-12 regression `pilot12/p12_probe.py`, candidate on the fresh setup DB | **87 / 0** | Enrolment, supplementary grants, isolation, passwords, migration idempotence. |
| Shared-device privacy `pilot09/privacy_probe.py`, P1–P7 in Chromium | **57 / 1** | All privacy scenarios pass. The failure is the probe's own cleanup lookup (see below). |
| Browser `tui_browser.py`, desktop 1366×900 and mobile 390×844 | **36 / 0**, 1 finding | N4 (long unbroken name on mobile). |

**Privacy-probe failure explained.** The cleanup check looks for the disposable accounts in the parameterless `GET /api/teacher/students`.

- Since Pilot-10 that request returns active accounts only, and it does so identically in b27f422 and the candidate (COMPAT).
- All five disposable `tuiprv*` accounts are `quarantined` in the database and in `?status=all`.
- So this is a stale probe assumption, not a regression.

### Functional coverage (FUNC and browser)

- **Search** across username and display name:
  - CJK (`陳大文`) and emoji;
  - literal `%`, `_`, `!`, `'`, `"` and `\`;
  - mixed case, which folds ASCII only (SQLite NOCASE/LIKE).
- **Status:** active, inactive (archived plus quarantined), all and unassigned.
- **Class and course filters:** English and Mandarin primary editions, and both together.
- **Sorting:** all six sort keys in both orders, with a stable id tie-break.
- **Page sizes:** 25, 50 and 100, plus a page past the end (empty, with the correct `matched`).
- **Management operations:** create, sign-in, save, reset, forced change, edit (username and display name), disable/enable, assign to a Mandarin class, end enrolment, unassigned, supplementary grant and revoke, class create/rename/archive/reactivate, backup.
- **Action targeting.** An action taken on a row from page 3 of a list sorted by display name descending changed exactly that student; this was verified against a snapshot of every status.
  - The browser repeats this on desktop through the header sort, and on mobile.
  - Panel grant and revoke change exactly that student's grants.
- **Course isolation:** progress and lessons do not cross between editions.
- **Legacy dashboard.** `progress.html` still loads and lists students under the candidate.
- **No errors.** The browser run, desktop and mobile, logged no console or page errors.

### Security (SEC)

- **Teacher boundary.**
  - Without basic auth: 401.
  - A forged `X-Glon-Teacher` header at the edge is stripped: 401.
  - A direct backend request without the header: 403.
- **CSRF.** Foreign and same-site cross-origin `Origin` on POST: 403.
- **Malformed paging.** These all return 400 with a JSON error:
  - `page`: `0`, `-1`, `abc`, `1.5`, `1e3`, `+1`, ` 1`, `%00` and `9223372036854775808`;
  - `per_page`: `0`, `-1`, `abc`, `501`, `100000000000` and `1;DROP TABLE students`.
  - The exceptions are the three wrap-around values in N2.
- **Other parameters.** Malformed `sort`, `order`, `status`, `class_id` and `course_id` values return 400. Examples: `(SELECT 1)`, `s.id`, `username;DROP TABLE students`, `asc;--`, `DESC`, `active' OR '1'='1`, `1 OR 1=1`, `0x1`, `x' OR '1'='1`, `../x`, `é` and a 97-byte course id.
  - The service stayed alive after each group.
- **Injection through `q`.** These payloads all return 200 and match only literally (0 rows), on both endpoints:
  - `' OR '1'='1`, `x' OR 1=1 --`, `'; DROP TABLE students; --`, `"); DROP TABLE x;--`;
  - `%' UNION SELECT hash,salt,… FROM students --`, `' ESCAPE '!' OR 1=1 --`, `\' OR 1=1`;
  - `''`, `a'b'c`, `%%`, `__`, `!!` and `!%`.
- **`q` encoding.** Invalid UTF-8, truncated UTF-8 and surrogates are rejected. 96-byte ASCII and CJK `q` values are accepted. NUL fails (N1).
- **Afterwards.** The schema, record counts and the target account are unchanged after all probes and refused POSTs.
- **JSON escaping.** Display names containing quotes, backslashes and DEL produce valid JSON and round-trip.

## 4. Scale and resources (live runtime, synthetic data)

**Population.** About 78% active, 9–10% archived and 13% quarantined.

- Primary enrolments: English 45%, English B 15%, Mandarin 15%, Mandarin B 10%, unassigned 15%.
- Supplementary grants on every 5th/6th student.
- Names include 96-byte, CJK, emoji and quote characters; one 64-byte username in every 97 students.

**Response times** (median of 5 runs; bytes are the response body):

| Request | N=100 | N=500 | N=1000 |
|---|---|---|---|
| New UI, page 1, 25 rows | 71 ms, 6.6 KB | 70 ms, 6.6 KB | 68 ms, 6.6 KB |
| New UI, page 1, 100 rows | 107 ms, 20 KB | 121 ms, 26 KB | 118 ms, 26 KB |
| Search / class filter / course filter | 72 / 71 / 76 ms | 75 / 69 / 81 ms | 79 / 68 / 80 ms |
| Sort by supplementary, 100 rows | 114 ms, 20 KB | 132 ms, 32 KB | 137 ms, 39 KB |
| Progress, 25 rows | 48 ms, 6.7 KB | 50 ms, 6.6 KB | 51 ms, 6.6 KB |
| **Legacy** list, active, **baseline** | 3,189 ms, 20 KB | 500 after 20.2 s | 500 after 26.9 s |
| **Legacy** list, active, **candidate** | 99 ms, 20 KB | 500 after 1.5 s | 500 after 1.6 s |
| **Legacy** progress, baseline / candidate | 3,291 / 84 ms | 500 after 20.0 s / 0.39 s | 500 after 25.7 s / 0.46 s |

**Student sign-in and save during teacher navigation.**

| Condition | Sign-in / save, median | p95 | Teacher requests | Errors |
|---|---|---|---|---|
| Candidate, idle | 136–139 / 93–95 ms | | | 0 |
| Candidate, new-UI navigation, N=100 / 500 / 1000 | 196–205 / 151–157 ms | ≤ 284 / ≤ 276 ms | about 115 per 20 s | 0 |
| Baseline, N=100, legacy dashboard loading | 172 / 90 ms | **3,948 / 3,151 ms** | median 3.2 s each | |

The candidate removes the multi-second stalls the legacy listing caused for students. It produces the same legacy bytes about 30 times faster.

**64 KiB response limit.**

- Above 64 KiB a request fails with HTTP 500 (16-byte body) and the **service stays alive**. A boundary search over every page size checked liveness after each response.
- At N=1000 (all statuses, display-name order) the largest successful `per_page` is 256 (63,773 bytes).
- Worst-case rows: a 96-byte name of `"` characters (192 bytes escaped), a 64-byte username, a grant on every row and a 64-byte class name.
  - 25 / 50 / 100 rows give 16,156 / 32,161 / 49,789 bytes. The UI's largest page fits, with 15.7 KB to spare.
  - 100 progress rows give 41,121 bytes.

**Memory.**

- Backend RSS starts at 13.7–13.8 MB in both builds.
- The candidate reaches 43–44 MB after about 130 navigation requests plus the student cycles. That figure is independent of N, so it is heap growth up to a steady state, not growth per row.
- The baseline ended at 22–23 MB, but only after its legacy requests, so the two figures are not directly comparable.
- Live production runs at about 41 MB.

**Function sites, code space and heap.**

- Inserting trivial `func` literals into the app block fails with `** resource error: site_table_full` at +4 in **both** builds, so headroom is **3 of 640**.
- The candidate uses no extra function sites.
- Code space is unchanged (no raw code).

## 5. Findings

There are no blockers.

| # | Class | Finding | Recommendation |
|---|---|---|---|
| N1 | non-blocking | A NUL byte in `q` (`q=%00`, `q=a%00b`) returns `500 {"error":"student count prepare failed"}`: the concatenated SQL is cut at the NUL. Nothing is injectable and the service stays alive. | Reject control bytes in `q` with 400, or bind `q` as a parameter. |
| N2 | non-blocking | `parse-int` wraps on 64-bit overflow. `page=18446744073709551617` gives page 1; `page=99999999999999999999999` returns page 1's data; `per_page=18446744073709551716` gives 100. API-ADDITIONS.md says out-of-range values return 400. | Reject more than 9 digits before parsing. |
| N3 | non-blocking (documentation) | API-ADDITIONS.md line 68 says `q` "is bound via SQLite parameters"; it is an escaped literal. | Correct the document, or bind `q` (which also fixes N1). |
| N4 | non-blocking (UI) | On a 390 px phone, a display name of 96 unbroken characters widens the layout to 1,515 px. A drawer opened from that page sits mostly off-screen, with Close at x = 1,592. Realistic names fit exactly (overflow 0 px). | `overflow-wrap:anywhere` on table cells and the drawer title. |
| N5 | non-blocking (compatibility) | The text of the 400 error for an invalid `class_id` changed from "valid class_id required" to "invalid class_id, q, course_id, sort, order, page or per_page". The status code and JSON shape are unchanged. | None needed unless a client matches on the text. |
| N6 | non-blocking, **planning risk** | Function-site headroom is 3 of 640, the same in baseline and candidate. Any change adding 4 or more `func` literals will fail to load (`site_table_full`). The deploy smoke test would catch it. | Address before the next feature: consolidate helpers, or ask for a larger-site server profile (GLON-RUNTIME-RESOURCE-AUDIT-01). |
| N7 | pre-existing | The legacy dashboard's unpaged lists fail with 500 above 64 KiB, about 270 or more matching students at typical row sizes (24.4 KB per 100 rows). Baseline takes 20–27 s to fail and the candidate 0.4–1.6 s; both stay alive. Today's classroom (5 active students) is far below this. | Retire `progress.html` in favour of `teacher.html`, or page it. |
| N8 | non-blocking | `per_page` accepts up to 500, the default kept for legacy callers. Unusual data can push a large page past 64 KiB (N7 behaviour). | Clients should use 100 or fewer, as the UI does. |

**Test-harness notes** (none of these are candidate defects):

- the SCALE 409s (above);
- the privacy-probe cleanup lookup (above);
- two invalid function-site methods:
  - a line prepended outside the app block stops the file being run as an app;
  - text appended after the block is never parsed;
  - both are kept as `evidence/vps/runs/sites-*-invalid.log`;
- browser runs 1–3, which had test faults: a hidden sort select on desktop, an uninitialised grant select, an early progress wait, and a vacuous overflow check comparing against `innerWidth`;
  - their logs are kept and the final run is `evidence/browser.log`.

## 6. Release readiness

- **Student tutorials remain valid.** No student page, service worker or manifest changed, and both editions' tutorials (`tut-20261212a` lineage, accepted at `6eacb846`) are unaffected.
- **The teacher interface needs its own short guide.** It is a new page with sections, filters, the Manage drawer, temporary passwords, class moves and supplementary grants. Today the classic dashboard is the only documented path. Recommend a one-page teacher guide with 4–5 screenshots, captured after N4 is fixed.
- **Deployment can be minimal and application-only.**
  - **Install:** `app9457.glon`, `web/classroom/teacher.html` (new) and `web/classroom/progress.html` into `/var/tmp/glon-card-accounts-stage`.
  - **Restart:** the user service.
  - **Schema:** no migration and no change to the database or the student web tree.
  - **Preflight:**
    - hash-check the three files against `9869d40a`;
    - back up the database (`sqlite3 .backup` plus an integrity check), as in the Pilot-12 procedure;
    - confirm that `site_table_full` does not occur: the app must start.
  - **Smoke test:**
    - student sign-in and save;
    - `/classroom/teacher.html` and `/classroom/progress.html` both return 200 behind basic auth;
    - parameterless `GET /api/teacher/students` returns the same rows as before.
  - **Rollback:** restore the previous three files (save them first: Pilot-12 `app9457.glon` `5f2f56bb…` and its `progress.html`; `teacher.html` did not exist) and restart. No data rollback is needed, because the change is read-only on data.
- **The trusted preview route** (`preview.canto.tungjung.nz/experimental/teacher-ui-01/`) awaits the operator's Caddy activation. It is not needed for deployment.

## 7. Evidence

The evidence is in `tests/independent/glon-languages-acceptance/teacher-ui-01/`. No credentials are stored there: the stack teacher login was read into memory or environment only, and every log was scanned for it.

| File | Purpose |
|---|---|
| `tui_seed.py` | independent synthetic population, `BASE_DB OUT_DB N` |
| `tui_accept.py` | phases COMPAT, FUNC, SEC, SCALE, LAT, WORST, UP and UPBASE, against a `p12stack.sh` stack, with baseline/candidate swaps |
| `tui_sites.py` | function-site headroom measurement |
| `tui_browser.py` | desktop and mobile browser acceptance (one Chromium, closed after the run) |
| `evidence/vps/*.log`, `tui-results.json` | suite outputs and raw measurements |
| `evidence/browser.log`, `evidence/browser/*.png`, `evidence/browser-run*.log` | browser results, screenshots and the superseded runs |
| `evidence/privacy.log`, `privacy-probe.json` | Pilot-09 privacy run against the candidate |
| `README.md` | how to re-run |

**Disk.** The test stack used 457 MB, and VPS free space went from 13,104 MB to 12,639 MB. The stack is stopped and kept for re-verification. Retire it after publication, subject to approval.
