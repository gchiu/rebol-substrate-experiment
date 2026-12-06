# ACCT-R4 results — minimal student accounts and progress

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


Status: **implemented and locally demonstrated.**  Not deployed to the live
Glon Languages service.

Baseline: `design/gpk-2-acct-r` at `8cadf512`, plus the ACCT-R4 work recorded
here.  Frozen S1 is unchanged (`./check-frozen-s1.sh` passes).

## What was built

- `apps/glon-languages-accounts/app.glon`
  - individual student login with scrypt verifiers;
  - sessions stored as SHA-256 token hashes, HttpOnly/Secure/SameSite cookies;
  - CSRF token on logout and lesson writes;
  - one opaque JSON state per student/lesson (existing learner model), with
    `started`, `completed`, `last_slide` and a per-lesson `version`;
  - `GET /api/sync` paged restore for another device;
  - stale `PUT /api/lesson` rejected with 409;
  - teacher lesson-completion query;
  - `VACUUM INTO` backup on the teacher route.
- `apps/glon-languages-accounts/web/`
  - minimal student login/progress page and teacher progress table.  The
    existing lesson player and curriculum remain outside this service.
- `profiles/vps-32m.profile`
  - 32 MiB managed heap (4,194,304 cells);
  - 131,072-entry GC worklist;
  - 2,000,000-cell loader;
  - 2,048 globals, 4,096 symbols, 4,096 sites;
  - 7,168-cell main return stack, 17,408-cell code cap.
- `tests/acct-r4/acceptance.py`
  - 30 students, login, save, cross-device restore, stale save, teacher view,
    backup, logout, 10 simultaneous students and peak-RSS check.
- ACCT-R2 HTTP bridge:
  - `modules/http.glon` keeps `http/current` until response take;
  - `http/response-ready` asks whether a response exists;
  - `glon_http.c` pumps queued sec/sqlite/file work before taking a response;
  - a normal handler return without a response is no longer turned into a 500
    inside Glon; the host reports 500 only after the pump produces none.

## Measured library budget

Budget probe on `vps-32m`, capabilities `http sec sqlite loop`, library `web`:

```text
runtime 12,945 code cells
code_free 1,882 / 17,152
loader_used 15,001 / 2,000,000
globals 150 / 2,048
symbols 287 / 4,096
sites 75 / 4,096
```

The application fits this code limit.  The frozen S1 map fixes the return-stack
top at 24,576 and the fixed runtime state at [24,576,32,768); under that map a
17,408 code cap leaves 7,168 cells of main return stack.  Raising the code cap
to 20,480 leaves only 4,096 stack cells and the deeper login/create callback
chain overflows it.  A 1 MiB code region would require relocating the fixed
runtime state and return stack, a separate memory-map change; it is not needed
for this application.

## Measured runtime

`python3 tests/acct-r4/acceptance.py --glon ./glon --max-rss-mib 100`:

- 30 accounts created;
- 30 individual logins;
- lesson completion/position stored for 30 students;
- second-device login and full SRS/lesson restore;
- stale save refused with 409 and did not overwrite;
- teacher saw 30 students and 15 completed lessons;
- 10 simultaneous login+save operations passed in **1.8–3.0 s**;
- backup created under the private working directory and reopened with 30
  students and lesson rows;
- logout revoked the session;
- peak RSS: **76–79 MiB** (`VmHWM` about 78,000–79,000 KiB) with
  `--http-threads 2`.

The test process used a loopback port chosen at runtime and a fresh temporary
`--io-root`; it did not contact the live service.

## Security and backup notes

- `app.glon` teacher routes rely on the existing teacher-only Caddy basic-auth
  route.  Do not expose `/api/teacher/*` directly.
- The example service file sets `WorkingDirectory` to the private `--io-root`
  and `UMask=0077`, so the database and `VACUUM INTO` backups are not
  world-readable.
- During the transition, keep the existing outer Caddy student basic auth or
  add login throttling.  The application uses scrypt but does not yet have a
  persistent login-failure rate limiter.
- SRS history is bounded to the 52,000-byte lesson body when syncing; current
  mastery state is always kept.  The browser/local export remains the full
  historical copy.

## Not done

- No production deployment or service restart.
- No change to live student data or the live web root.
- No attempt/exercise analytics.
- No 1 MiB code-region relocation.

## Run

```sh
make acct-r4-test
# or, after building the vps-32m binary:
python3 tests/acct-r4/acceptance.py --glon ./glon --max-rss-mib 100
```

See `apps/glon-languages-accounts/README.md` for build/run details.

## Glon Languages integration verification

Staging tree built from the published application with
`integrations/glon-languages/install-staging.sh`:

- actual `learner.js` and `cloud.js` exercised in Node against the staging
  HTTPS service:
  - existing browser profile migrated on first login;
  - SRS items and history uploaded and restored;
  - lesson completion and resume position uploaded and restored;
  - per-lesson version advanced;
  - fresh device restored completion, position, items and history;
- published static tree served by the Glon `--http-root` handler:
  `/student/`, `curriculum.json`, a lesson bundle and an audio file all 200;
- Caddy staging with student and teacher basic auth:
  - student routes require student auth;
  - `/api/teacher/*`, `/classroom/*` and `/author/*` require teacher auth;
  - student credentials are rejected on teacher routes;
  - the teacher API route reaches Glon only with the injected
    `X-Glon-Teacher: 1` header;
  - `/classroom/progress.html` shows the migrated student and completion;
- course separation verified with the same lesson id stored under two courses;
- login rate limiting verifies five failures then HTTP 429;
- teacher routes without the internal header return 403 even on loopback.

The integration is staged only.  The live service and Caddy were not changed.
The existing shared student basic-auth remains in place for rollout.

## Actual browser verification

The staging tree was driven with headless Chromium through Caddy:

- login and migration of an existing browser profile;
- opening an actual lesson from the existing lesson player, completing it via
  the player's completion message;
- starting daily review from the actual review UI, revealing and rating a card,
  and verifying the review history and SRS state reached SQLite;
- logout, then `/api/session` with cache disabled returned no student;
- a second browser context with no local storage logged in and restored
  lesson completion, position, SRS items and review history;
- the teacher progress page showed the student and completion;
- published curriculum, a lesson bundle and audio all returned 200.

A real browser sends more than 16 request headers.  The initial staging run
dropped `X-CSRF-Token` because `GLON_HTTP_MAX_REQUEST_HEADERS` was 16; it is now
32, and the browser flow passes.  This is an HTTP host header bound, not a
runtime/parser/evaluator change.

## Curriculum/audio preservation

The integration patches change only `web/student/`, `web/classroom/` and
`deploy/`.  `data/publishing` remains authoritative.  Deployment order is:
static web deploy, then the existing GL-OPS-1 `python3 tools/sync-content.py`
overlay.  No curriculum, bundle, audio, teacher draft, classroom or authoring
store is replaced by this work.
