# GL-LANGUAGES-TEACHER-UI-01 — scalable teacher administration redesign

Date: 2026-12-17
Branch: `teacher-ui-01` (created from accepted Pilot-12 baseline `b27f422`)
Status: **implementation and isolated tests complete; pending independent
acceptance and operator activation of the trusted preview path. No production
or live classroom deployment.**

## 1. Goal and constraints preserved

Redesign the teacher administration interface for classrooms with hundreds or
thousands of students without disrupting the live Pilot-12 classroom or the
shared preview.

Preserved invariants verified in this work:

- Accepted Pilot-12 candidate and preview (`docs/design/class-enrolment-01/`
  and `/var/tmp/glon-class-enrolment-01-preview`) were not modified;
  `sha256sum -c docs/design/class-enrolment-01/candidate/SHA256SUMS` passes.
- Frozen S1 files are unchanged; `./check-frozen-s1.sh` reports `S1 substrate
  frozen at f90496c…; all frozen files unchanged`.
- No runtime/frozen S1 changes, no database schema migration, no production
  database or live staging service change, no curriculum or student-interface
  change, no bulk account modification, and no change to student
  authentication/password mechanics or progress/SRS semantics.
- Existing teacher APIs and individual operations (create/edit/reset/disable/
  enable, class create/rename/archive/reactivate, primary assign/transfer/end,
  supplementary grant/revoke/regrant, backup, teacher-header/Origin/auth
  checks) are unchanged and re-tested.

## 2. Deliverables

| Deliverable | Path |
|---|---|
| Isolated candidate app (additive API) | `docs/design/teacher-ui-01/candidate/app9457.glon` |
| New teacher UI page | `docs/design/teacher-ui-01/candidate/web/classroom/teacher.html` |
| Classic fallback page copy (API path-prefix aware) | `docs/design/teacher-ui-01/candidate/web/classroom/progress.html` |
| Proposed additive API contract (for separate review) | `docs/design/teacher-ui-01/API-ADDITIONS.md` |
| Synthetic 100/500/1000 seeder | `tests/teacher-ui-01/seed_synthetic.py` |
| Isolated preview builder/launcher | `tests/teacher-ui-01/setup_preview.py` |
| API correctness, preservation, management and latency test | `tests/teacher-ui-01/api_test.py` |
| Desktop/mobile browser acceptance | `tests/teacher-ui-01/browser_test.js` |
| Targeted correction regression checks | `tests/teacher-ui-01/corrections_test.py` |
| Minimal application-only deployment/recovery procedure | `docs/design/teacher-ui-01/DEPLOYMENT.md` |
| Illustrated teacher guide (release documentation) | `docs/design/teacher-ui-01/teacher-guide/README.md` |
| Prepared trusted-edge Caddy snippet | `docs/design/teacher-ui-01/preview/preview.canto.tungjung.nz.caddy` |
| Prepared root-Caddyfile route helper | `docs/design/teacher-ui-01/preview/prepare-teacher-ui-caddy-route.py` |
| Screenshots and measurement JSON | `docs/design/teacher-ui-01/evidence/` |

The candidate app listens on `9455` like the accepted candidate; the isolated
preview launcher rewrites only the loopback copy to `9501`. The new UI and
fallback use relative/path-aware API calls (`APP_BASE + "/api/teacher/..."`)
so the same files work at `/classroom/...` on the loopback preview and under
the trusted `/experimental/teacher-ui-01/` prefix.

## 3. New teacher UI

`teacher.html` is a self-contained, responsive, no-framework page with four
sections:

1. **Overview** — active students, archived/quarantined account count, active/
   archived classes, course editions and a class summary.
2. **Students** — compact table (cards on narrow screens) with:
   - server-side search by display name or username (debounced/Enter);
   - account-status filter (active by default; archived/quarantined hidden
     unless requested; all accounts optional);
   - primary-class filter (including unassigned), course filter;
   - sortable columns (student name, username, status, primary class, course,
     supplementary) and mobile sort/order selects;
   - pagination 25/50/100 with first/prev/next/last and page status;
   - concise course names (`Cantonese Foundations`, `Mandarin Edition`) rather
     than internal IDs;
   - one `Manage` button per student opening a detail drawer.
3. **Classes** — class list with course/status/enrolment counts, create-class
   form, rename, archive/reactivate with confirmations.
4. **Progress** — paginated active-student progress history (started/completed
   counts, last update), search, class view, course-history view, per-page
   25/50/100.

The student detail drawer contains:

- account summary and primary class/course/supplementary summary;
- account edit (`display_name`, username with confirmation on username
  change);
- password reset with temporary-password validation (8–128 bytes), explicit
  confirmation, and a success message stating sessions are revoked and a
  change is forced at next sign-in (passwords are never rendered);
- account status disable/enable with explicit confirmation (disable warns that
  sessions are revoked);
- primary class assign/transfer and end enrolment with explicit confirmations;
- supplementary grant/revoke with explicit confirmations and history kept.

All state-changing operations use the existing individual APIs; the UI adds
confirmation dialogs only. UI error/status lines show actionable messages and
never include credentials. Classic `/classroom/progress.html` remains linked
and functional as fallback (tested at 100 synthetic students; see §6 for the
pre-existing scale limit).

## 4. API changes (summary)

Full contract and review notes: `docs/design/teacher-ui-01/API-ADDITIONS.md`.

`GET /api/teacher/students` and `GET /api/teacher/progress` gain optional
additive parameters:

- students: `q`, `course_id`, `sort`, `order`, `page`, `per_page`;
- progress: `q`, `page`, `per_page`.

Responses retain all legacy fields and add `q`, `course_id` (students),
`sort`, `order`, `page`, `per_page`, `matched`, `pages`. Defaults preserve
legacy calls (`status=active`, `sort=username`, `order=asc`, `page=1`,
`per_page=500`). Invalid values return 400. All sorting uses a fixed allowlist.
Search, status, class and course values are passed as bound SQLite parameters
through the existing `app/db-bind` helper (no runtime/SQLite change); LIKE
wildcards `%`, `_`, `!` are escaped with `ESCAPE '!'` and apostrophes are
literal. Embedded NUL bytes in `q`, non-UTF-8/overlong search text, and
overflow-risk/invalid pagination integers are rejected with HTTP 400; invalid
`class_id` keeps the legacy `valid class_id required` message. No schema
migration or write-path change was made.

Performance implementation: both endpoints return one SQLite `json_object`
row per student and the response body is a nested block of per-row strings
flattened once by the host (bounded response buffer). This avoids quadratic
Glon string concatenation and the 16 KiB single-row reply limit. The corrected
candidate reduces app `func` literals from 560 to 557 (net −3) by reusing
`app/db-bind`, and stays within the 16-local and 511-cell block limits. The
independent acceptance finding of only 3/640 free function sites is recorded
in `GLON-ARCHITECTURE-MEMORY.md` for separate architectural investigation;
runtime limits were not increased.

### Corrections after independent acceptance (2026-12-18)

Targeted corrections implemented on the same branch after Claude's ACCEPT
report at `9869d40a`:

- **API:** NUL in `q` → 400; search/filter/course SQLite parameter binding with
  literal `%`/`_`/`!`/apostrophe semantics; pagination integers limited to
  at most 15 decimal digits and page/per_page range validation; invalid
  `class_id` legacy message retained. `API-ADDITIONS.md` corrected to describe
  the implementation accurately.
- **Mobile:** `overflow-wrap:anywhere`/min-width/max-width rules wrap long
  unbroken Unicode names in cards and detail summaries; drawer uses
  `width:min(480px,100vw)`, wrapping header and scrollable body so the close
  button and controls remain reachable at 320px; desktop styles/behaviour
  unchanged.
- **Resources:** no runtime limit or SQLite change; app `func` literals
  560→557. Corrected app loads under the existing server-profile runtime.
- **Verification:** `corrections_test.py` **167 checks passed** including NUL,
  overflow/invalid pagination, literal special-character search and SQL
  injection, bounded course filter, pagination/page-2 student selection,
  legacy compatibility and the full existing N=100 management/password/
  enrolment/progress preservation suite. Updated browser test passed with 0
  errors; new 320px long-Unicode checks: `docOverflow=0`, `rowRight=292/320`,
  panel `0..320` and close button at `16..70` (`mobile-long-unicode-name.png`,
  `mobile-long-unicode-name-panel.png` in `evidence/`). The full 1000-student
  latency benchmark was not repeated because the binding correction preserves
  the query/response architecture; the same N=100 benchmark environment was
  reused.
- **Deployment:** minimal application-only deploy/rollback procedure prepared at
  `docs/design/teacher-ui-01/DEPLOYMENT.md` (three overlay files, Python
  sqlite3 integrity/backup — no sqlite3 CLI, pre/post teacher-listing records
  for comparison, `systemctl --user` only for `glon-accounts-staging.service`,
  backup-retained rollback of `teacher.html`, app-only rollback preserving
  DB/runtime/student files). Not executed; operator approval required.
- **Illustrated teacher guide:** included in release documentation at
  `docs/design/teacher-ui-01/teacher-guide/README.md` with 13 illustrations
  covering search/filters/sort/pages, password reset (linking the student
  tutorial `#password`), primary class, supplementary access, disable/enable,
  classes, progress and phone use; it is documentation only, not part of the
  three-file overlay.

## 5. Isolated preview (loopback only)

Primary isolated preview:

- root: `/var/tmp/glon-teacher-ui-01-preview`
- backend: `https://127.0.0.1:9501` (independent mutable files, 32 threads)
- Caddy fixture: `https://127.0.0.1:9503` (teacher Basic auth, proxy injects
  `X-Glon-Teacher: 1`, redacts cookies/auth headers from access logs)
- internal preview URL: `https://127.0.0.1:9503/classroom/teacher.html`
- fallback URL: `https://127.0.0.1:9503/classroom/progress.html`
- synthetic database: 1,000 students (800 active, 100 quarantined, 100
  archived, 4 classes, enrolments, supplementary grants and lesson rows),
  generated deterministically; teacher password is in the mode-0600 file
  `/var/tmp/glon-teacher-ui-01-preview/private-teacher.txt` and is not in Git.
- mutable-inode isolation check: `455` mutable files independent, `5109`
  immutable files shared with the accepted preview, `problems: []`.

Additional small isolated fallback fixture used for the classic dashboard
browser check (100 synthetic students, separate ports/DB):
`/var/tmp/glon-teacher-ui-01-preview-fallback` at `9511/9513`.

The accepted Pilot-12 preview remains on its own ports/services and its app is
byte-unchanged. The live staging services (9455/9456) and production
(`learn.tungjung.nz`) were not touched.

## 6. Tests and evidence

Commands run on 2026-12-17 (environment: isolated loopback preview or fresh
temps; `glon-o2` server-profile runtime from
`/var/tmp/glon-srs9-runtime/glon-o2`):

```sh
python3 tests/teacher-ui-01/setup_preview.py
TUI_PREVIEW_TARGET=/var/tmp/glon-teacher-ui-01-preview-fallback \
  TUI_BACKEND_PORT=9511 TUI_CADDY_PORT=9513 TUI_PREVIEW_STUDENTS=100 \
  TUI_PREVIEW_SEED=20261218 python3 tests/teacher-ui-01/setup_preview.py
python3 tests/teacher-ui-01/api_test.py
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  TUI_FALLBACK_BASE=https://127.0.0.1:9513 \
  TUI_FALLBACK_TEACHER_FILE=/var/tmp/glon-teacher-ui-01-preview-fallback/private-teacher.txt \
  node tests/teacher-ui-01/browser_test.js
```

Results:

- **API test: 170 checks passed** (`TEACHER_UI_API_OK`), across N=100
  (legacy compatibility + management/preservation) and N=500/1000
  (additive parameters, search escapes/injection, filters, all sort keys,
  pagination 25/50/100, auth/Origin boundaries). Management checks verify
  every original operation and that synthetic student progress, password
  state/sessions/events, enrolments, supplementary history and class rows are
  preserved; backup integrity passes.
- **Browser test: passed** (`TEACHER_UI_BROWSER_OK`) with 0 page errors and 0
  console errors; 11 confirmation/prompt dialogs observed and handled.
  Verified Overview/Students/Classes/Progress, search, filters, sort,
  pagination 25/50/100, single Manage button, drawer edit/reset/disable/
  enable/class assign/end/grant/revoke, archive/reactivate/create class,
  fallback dashboard rows, and mobile 390×844 layout (`thead` hidden, rows as
  cards, manage button visible, no horizontal overflow, full-width drawer).
  Screenshots saved in `docs/design/teacher-ui-01/evidence/`:
  `desktop-overview.png`, `desktop-students.png`,
  `desktop-student-panel.png`, `desktop-student-panel-actions.png`,
  `desktop-classes.png`, `desktop-progress.png`,
  `desktop-fallback-progress.png`, `mobile-students.png`,
  `mobile-student-panel.png`.
- **Fallback:** classic `/classroom/progress.html` rendered 80 student rows on
  the 100-student isolated fallback fixture. On the 1,000-student preview the
  classic dashboard's single no-parameter list request exceeds the host's
  pre-existing response limits; this is the pre-existing scale limitation
  that motivated the redesign. The new UI always sends explicit pagination.
- **Trusted-prefix path preparation:** the helper produced a valid candidate
  config from a synthetic preview block; `caddy validate` printed `Valid
  configuration`; a temporary loopback Caddy using the snippet returned 401
  unauthenticated, 200 for the teacher page/fallback/API under
  `/experimental/teacher-ui-01/...`, and left vocabulary/shared catch-all
  routes unchanged. The real root Caddyfile was not read/modified by this
  agent; root Caddy `MainPID 1181096` and production/staging processes were
  untouched.
- **Frozen/baseline checks:** `./check-frozen-s1.sh` OK; accepted candidate
  `SHA256SUMS` OK; preview isolation check `problems: []`.

### Measurements (100 / 500 / 1,000 synthetic students)

Raw data: `docs/design/teacher-ui-01/evidence/api-bench-results.json` (5
repeats; medians in ms except RSS). Configuration: server-profile runtime
(`--http-bridge --host-bridge native`, server profile, 8 test threads) on
synthetic DBs with deterministic 100/500/1000 students; loopback.

| Operation (median ms) | N=100 | N=500 | N=1000 |
|---|---:|---:|---:|
| Students page 1 (`per_page=25`, username asc) | 78.4 | 78.0 | 77.7 |
| Search username (`q=stu0001`) | 63.7 | 62.5 | 63.1 |
| Search display name (`q=Synthetic 00`) | 85.6 | 85.1 | 84.5 |
| Filter class | 75.6 | 75.9 | 78.3 |
| Filter course | 83.3 | 83.2 | 82.7 |
| Filter inactive (archived/quarantined) | 68.4 | 70.8 | 71.1 |
| Pagination page 2 | 78.0 | 77.3 | 80.9 |
| Last page (`per_page=100`) | 114.4 | 131.9 | 133.7 |
| Progress page 1 | 47.5 | 48.6 | 50.2 |
| Progress search | 53.3 | 55.4 | 58.2 |
| Server peak RSS (KiB) | 21,580 | 21,952 | 22,928 |

The query plan is effectively flat with population size at N=100–1000; the
100-row list page at N=1000 improved from ~4.2 s (naive per-row Glon string
building) to ~0.13 s with the row-JSON + nested response body implementation.

Browser metrics at 1,000 synthetic students
(`evidence/browser-metrics.json`, Chromium headless, 1440×950 desktop):
overview network-idle ~1.98 s; navigation duration ~1.34 s; 792 DOM nodes;
JS heap used ~4.54 MB (limit ~1.04 GB); teacher API calls ~19–94 ms in the
activity trace; mobile layout had 0 horizontal overflow.

## 7. Prepared trusted edge route (operator action pending)

Do not expose `127.0.0.1:9503` or any high port to teachers/students. The
trusted browser-facing target is:

```text
https://preview.canto.tungjung.nz/experimental/teacher-ui-01/
  -> /experimental/teacher-ui-01/classroom/teacher.html
```

The snippet `docs/design/teacher-ui-01/preview/preview.canto.tungjung.nz.caddy`
is additive under `/experimental/teacher-ui-01/` only: teacher Basic auth,
strips the prefix, removes client `X-Glon-Teacher`, injects `X-Glon-Teacher: 1`,
and proxies to the isolated loopback backend `https://127.0.0.1:9501` with
TLS verification disabled only for the loopback hop. It does not alter shared
preview/student/vocabulary/production routes. The helper
`docs/design/teacher-ui-01/preview/prepare-teacher-ui-caddy-route.py` inserts
the marked snippet before the first existing `handle`/`route` in the
`preview.canto.tungjung.nz` site block.

Operator activation (per release policy §10.8; root Caddy is `admin off`):

```sh
REPO=/home/graham/repos/glon-acct-r
SNIPPET="$REPO/docs/design/teacher-ui-01/preview/preview.canto.tungjung.nz.caddy"
HELPER="$REPO/docs/design/teacher-ui-01/preview/prepare-teacher-ui-caddy-route.py"
CADDY=/home/graham/.local/bin/caddy
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
sudo cp -a /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.pre-teacher-ui-$STAMP"
sudo python3 "$HELPER" --input /etc/caddy/Caddyfile \
  --snippet "$SNIPPET" --output /etc/caddy/Caddyfile.new
sudo "$CADDY" validate --config /etc/caddy/Caddyfile.new --adapter caddyfile
# Review diff; then install mode 0600 and reload gracefully (never restart):
sudo install -o root -g root -m 0600 /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
BEFORE=$(systemctl show glon-languages-caddy.service -p MainPID --value)
sudo kill -USR1 "$BEFORE"
sleep 1
[ "$(systemctl show glon-languages-caddy.service -p MainPID --value)" = "$BEFORE" ]
```

The snippet reuses the existing preview teacher bcrypt hash from the
vocabulary/mandarin snippets; if the operator has rotated the teacher
credential, update the hash and the isolated preview's teacher credential
together before activation. After activation verify, using the public hostname
without `-k`: unauthenticated `/experimental/teacher-ui-01/classroom/teacher.html`
returns 401; teacher-authenticated returns 200; `/experimental/teacher-ui-01/api/teacher/classes`
returns 200 JSON; shared preview/student/vocabulary paths and production remain
healthy; `MainPID` and `NRestarts` are unchanged. Root Caddy is operator-owned
and was **not** modified here, so live trusted-path completion remains pending.

## 8. Incremental disk usage

Measured 2026-12-17 (`du -sk` / `st_blocks`, no cleanup performed):

| Item | Size |
|---|---:|
| Repo additions (`docs/design/teacher-ui-01` + `tests/teacher-ui-01`) | ~2.2 MiB (2,008 + 168 KiB) |
| Primary preview unique mutable files (`st_nlink == 1`) | ~9.8 MB (9,601,024 bytes across 455 files) |
| Shared immutable web files (hardlinked to accepted preview) | 0 incremental (371 MB visible, 5,109 files shared) |
| Primary preview app/DB/Caddy/logs | <1 MB (+ synthetic DB ~0.68 MB) |
| Fallback 100-student preview unique files + DB | ~9.8 MB + ~0.17 MB DB (optional test fixture; can be stopped/retired after acceptance) |
| Synthetic benchmark DBs under `/var/tmp/glon-teacher-ui-01-bench` | ~2.1 MiB total (1,048 + 404 + 680 KiB) |

No existing databases, backups, services, evidence, OpenViking data or frozen
files were deleted. `/tmp` remained ~24% used; `/` had ~13 GB free.

## 9. Limitations and follow-up

- Independent acceptance and explicit operator approval are required before
  any promotion/deployment. The root Caddy route is prepared but not active.
- The legacy no-parameter list endpoint remains limited by the platform's
  64 KiB HTTP response/system limits at hundreds of active students (and the
  classic dashboard is not paginated); the new UI avoids this by explicit
  `per_page <= 100`. A future change to the legacy default/fallback paging
  should be an explicit backward-compatibility decision, not an incidental
  change.
- Independent acceptance measured two application-capacity limits:
  (a) only 3 of the 640 server-profile function sites free (637/640) in both
  baseline and accepted candidate; adding 4+ new `func` literals fails load
  with `site_table_full` (corrected app reduces literals 560→557, net −3, via
  existing `app/db-bind`); and (b) only 14–15 free elements in the single
  top-level block's hard 511-element cap, so only three more top-level
  `name: func` definitions fit and the fourth fails load with
  `parse error: too_large`. Both limits are recorded in
  `GLON-ARCHITECTURE-MEMORY.md` for separate architectural investigation;
  future work must preserve/re-measure parse/load, avoid new function sites
  blindly and put new helpers in nested blocks/contexts or replace definitions.
- The fallback fixture preview on 9511/9513 is a test aid; only the primary
  preview on 9501/9503 is the intended isolated teacher preview.

## 10. References

- `docs/design/teacher-ui-01/API-ADDITIONS.md`
- `docs/design/teacher-ui-01/DEPLOYMENT.md`
- `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md` and `01A.md` (Pilot-12 base)
- `docs/GLON-LANGUAGES-RELEASE-POLICY.md` §1.1, §7, §10.8
- OpenViking record: `viking://resources/glon-languages/teacher-ui-01.md`
