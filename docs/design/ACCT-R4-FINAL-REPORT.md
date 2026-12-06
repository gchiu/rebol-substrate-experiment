# ACCT-R4 final integration report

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


Status: **implementation and staging integration accepted provisionally.** No
production deployment has been made.

Repository: `/home/graham/repos/glon-acct-r`
Branch: `design/gpk-2-acct-r`
Accepted baseline: `8cadf512` (CI run `47617100548` green)
Frozen S1: unchanged; `./check-frozen-s1.sh` passes.

---

## 1. Commits and push status

Local commits:

```text
d957464 docs(acct-r4): record browser verification and content-preserving deploy order
657125a acct-r4: verify browser flow and accept full browser headers
3c5469d acct-r4: student accounts, progress sync and Glon Languages integration
8cadf51 tests: compare http builds with the base commit's CivetWeb date
```

The working tree is clean.

**Push failed because this environment has no GitHub credentials:**

```text
HTTPS: fatal: could not read Username for 'https://github.com'
SSH:   git@github.com: Permission denied (publickey)
```

The branch is ready at `d957464`; the owner must push it or supply a credential.

---

## 2. OpenViking records

Exact runtime baseline and provisional HTTP bridge changes:

```text
viking://resources/glon-languages/gl-acct-r4-runtime-baseline.md
```

The existing ACCT decision/plan record was updated with the ACCT-R4 progress
and the pending canonical R2 reconciliation:

```text
viking://resources/glon-languages/gl-acct-0-decisions-and-acct-r-plan.md
```

These record:

- baseline `8cadf512`;
- local implementation commits;
- `vps-32m` profile and measured budgets/RSS;
- the provisional callback pre-response bridge;
- the `--http-root` static-serving change;
- the browser request-header fix;
- staging/browser verification;
- the explicit warning that canonical ACCT-R2 (`--http-bridge`, accepted
  32-worker transport) must be reconciled before deployment.

---

## 3. Runtime baseline

### 3.1 `vps-32m` profile

`profiles/vps-32m.profile`:

```text
CODE_CAP        17,408   (code limit 17,152; main return stack 7,168)
MANAGED_CELLS   4,194,304 (32 MiB at 8 bytes/cell)
WORKLIST        131,072 entries, after heap
LOADER_CELLS    2,000,000
TAIL_CELLS      1,024
TASKS           3 x 3,400 (DS 400 / RS 3,400)
GLOBAL_CAP      2,048
SYM_CAP         4,096
SITES           4,096, after worklist
MEM_CELLS       6,374,000 derived (about 48.6 MiB of M[])
```

Frozen-map note: the map caps `CODE_CAP` at 20,480 with the minimum 4,096-cell
return stack. At 17,408 the profile keeps 7,168 stack cells. A true 1 MiB code
region would require relocating fixed runtime state; it is not part of this
implementation and is not needed by the application.

### 3.2 Measured budget

Budget probe on `vps-32m`, capabilities `http loop sec sqlite`, library `web`:

```text
runtime code 12,945
code_free     1,882 / 17,152
loader_used  15,001 / 2,000,000
globals        150 / 2,048
symbols        287 / 4,096
sites           75 / 4,096
```

### 3.3 Measured physical memory

ACCT-R4 acceptance, 30 students, logins, SQLite progress, teacher queries,
backup and 10 simultaneous login+save:

```text
peak RSS     76-79 MiB VmHWM
HTTP threads 2
10 simultaneous login+save: about 1.8-2.9 s
scrypt       N=16384 r=8 p=1, about 16 MiB transient
```

This is below the approximately 100 MiB target.

---

## 4. Provisional HTTP bridge changes

These are in `modules/http.glon`, `glon_http.c`, `glon_http.h` and `glon.c`.
They are **not** the canonical ACCT-R2 design.

### 4.1 Request lifetime

- `http/dispatch` no longer clears `http/current` and no longer turns a normal
  handler return without a response into an immediate 500.
- `http/current` stays live until `http/take-response`.
- New `http/response-ready` returns 1/0 without consuming or clearing the
  response.
- `http/take-response` clears both `http/response` and `http/current`.

### 4.2 Pre-response service pump

- After `http/dispatch`, if no response is ready, `glon_http.c` calls the host
  pump before taking the response.
- The pump drains sec, sqlite and file queues; callbacks may call
  `http/respond` while the request is still current.
- If no response exists after the pump, the host sends 500.
- Synchronous handlers keep their previous behaviour; the post-response pump
  remains for R1-style queued work.

### 4.3 Headers and body

- `GLON_HTTP_MAX_REQUEST_HEADERS` raised from 16 to 32. A real browser sends
  more than 16 request headers; the old bound dropped `X-CSRF-Token` before
  `http/header` could read it.
- `GLON_HTTP_REQUEST_BODY_HARD` is 4,096 on the 64K map and 65,536 on a
  substantially larger managed heap. `--http-max-body` still defaults to 2,048.

### 4.4 Static serving

- `glon.c` adds `--http-root DIR`.
- `glon_http.c` serves bounded GET/HEAD files from `--http-root` before Glon
  dispatch. `/api` paths, parent components and backslashes fall through to
  Glon.
- Static files never enter the Glon bridge.

No new S1 primitive, HOST id, parser/evaluator change or parallel error system
was introduced.

---

## 5. Account/progress service

`apps/glon-languages-accounts/app.glon`:

- individual student login with scrypt verifiers;
- session tokens stored only as SHA-256 hashes;
- HttpOnly/Secure/SameSite=Lax cookie;
- CSRF required for logout and lesson writes;
- per-course, stable lesson-id progress with `started`, `completed`,
  `last_slide` and a per-lesson version;
- opaque learner/SRS JSON, not parsed by the server;
- stale save refused with 409;
- paged `/api/sync` for cross-device restore;
- login rate limiting: five failures lock a username for five minutes;
- teacher routes require `X-Glon-Teacher: 1` plus Caddy teacher auth;
- `VACUUM INTO` backup;
- example service with private `WorkingDirectory` and `UMask=0077`.

Tests:

```text
tests/acct-r4/acceptance.py
make acct-r4-test
```

The server acceptance passed: 30 students, 30 logins, lesson save, >8-lesson
sync paging, course separation, stale-save refusal, teacher progress, ten
simultaneous students, backup, logout, rate limiting and peak-RSS check.

---

## 6. Glon Languages client integration

Client adapter:

```text
integrations/glon-languages/student/cloud.js
```

It:

- keeps the existing `learner.js` model and localStorage profiles;
- writes a pre-merge backup to localStorage before the first cloud merge;
- migrates local lesson progress and SRS JSON on first login;
- adds debounced, per-lesson versioned uploads through `L.saveProfiles`;
- restores completion, position, SRS items and history on another device;
- sends the course id from `COURSE.id`, keeping progress separated by course.

Staging patches:

```text
integrations/glon-languages/patches/index.html.patch
integrations/glon-languages/patches/app.js.patch
integrations/glon-languages/patches/classroom-index.html.patch
integrations/glon-languages/patches/Caddyfile.template.patch
integrations/glon-languages/classroom/progress.html
```

Install helper:

```sh
sh integrations/glon-languages/install-staging.sh \
  /home/graham/glon-languages \
  /var/tmp/glon-languages-acct-r4-stage
```

---

## 7. Actual browser verification

Verified against the staging tree through Caddy with headless Chromium:

- student login and migration of an existing browser profile;
- opening an actual lesson from the existing lesson player and completing it
  through the player's completion message;
- starting daily review in the actual review UI, revealing and rating a card;
- lesson completion and review/SRS state persisted to SQLite;
- logout revoked the session; the session check must bypass browser cache
  (`/api/session?t=...`), because a cached fetch otherwise shows the old user;
- a second browser context with no local storage restored completion,
  position, SRS items and review history;
- teacher progress page showed the student and completion;
- published `/student/`, curriculum, lesson bundle and audio returned 200;
- Caddy student routes require student auth;
- `/api/teacher/*`, `/classroom/*` and `/author/*` require teacher auth;
- student credentials are rejected on teacher routes.

The real browser run discovered the 16-header limit; after raising the bound to
32, the flow passed. The browser test used an isolated staging origin and a
self-signed certificate; no production service was contacted.

Staging artifacts were under:

```text
/var/tmp/acct-r4-languages-staging2
/var/tmp/acct-r4-caddy2
```

Staging servers were stopped after verification.

---

## 8. Curriculum, audio and GL-OPS-1 preservation

The integration patches touch only:

```text
web/student/
web/classroom/
deploy/
```

`data/publishing` remains authoritative. Deployment order must be:

1. deploy the static web tree;
2. run the existing GL-OPS-1 overlay:

```sh
python3 tools/sync-content.py
```

No curriculum, lesson bundle, audio file, teacher draft, classroom state,
authoring store or publishing store is replaced by this integration.

---

## 9. Production status and remaining action

- No production deployment.
- No production service restart.
- No live student data change.
- Shared student basic auth remains in place.
- No production curriculum/audio change.
- Canonical ACCT-R2 is still being completed separately by Claude using
  `--http-bridge` and the accepted 32-worker HTTPS transport.
- The bridge in this report is provisional and must be reconciled with that
  implementation before production deployment.
- The local branch still needs to be pushed by the owner or with credentials.

No further independent runtime development is planned.
