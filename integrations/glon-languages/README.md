# Glon Languages integration (ACCT-R4)

This directory carries the client-side connection between the existing
Cantonese learner application and the ACCT-R4 account service.

## Contents

- `student/cloud.js` — login panel, migration, paged restore and debounced
  versioned saves.  It uses the existing `learner.js` model and localStorage;
  it does not replace the scheduler or the lesson player.
- `patches/index.html.patch` — loads `cloud.js`.
- `patches/app.js.patch` — exposes the course id and waits for the cloud merge
  before the learner profile is read.
- `patches/sw.js.patch` — keeps API responses out of the service-worker
  static cache (otherwise a cached pre-login `/api/session` can survive the
  login reload).
- `patches/Caddyfile.template.patch` — teacher-only `/api/teacher/*` route with
  an internal `X-Glon-Teacher: 1` header.  The Glon app rejects teacher routes
  without that header even on loopback.
- `classroom/progress.html` and `patches/classroom-index.html.patch` — the
  teacher lesson-completion page and its Classroom link.
- `student/mandarin-index.html` — Simplified-Chinese integrated Mandarin
  student shell template (account badge, profile suppression, cloud slot and
  `cloud.js`); used by
  `integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py`.

## Integrated Mandarin edition (GL-LANGUAGES-MANDARIN-03)

`integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py`
builds the authenticated `/courses/mandarin/` edition from the existing four
Mandarin lesson sources under the same Pilot-12 account/session/sync service.
It writes a Simplified-Chinese localized account/cloud/student/lesson UI and
keeps the accepted `zh-CN-XiaoxiaoNeural` / `-5%` / 24 kHz 48 kbps mono MP3
narration plus shared Cantonese audio. Immutable assets (WASM, libs, fonts,
characters, 80 shared Cantonese recordings) are hard-linked from the target
web root; the 173 Mandarin narration MP3s come from the existing repo source;
all mutable shell files are independent inodes. Candidate overlay files live at
`docs/design/class-enrolment-01/candidate/web/courses/mandarin/` (no duplicated
audio/fonts/characters/libs/WASM); deployment runs
`--install-assets-only` into the staged tree. See
`docs/design/GL-LANGUAGES-MANDARIN-03.md`.

The account service itself is in `apps/glon-languages-accounts/`.

## Staging install

`install-staging.sh` copies the published web tree, applies the three patches,
and writes a staging web root.  Example:

```sh
sh integrations/glon-languages/install-staging.sh \
  /home/graham/glon-languages /var/tmp/glon-languages-acct-r4-stage
```

Then run the ACCT-R4 server from the staging private directory:

```sh
IC=/home/graham/repos/glon-acct-r
mkdir -p /var/tmp/glon-languages-acct-r4-stage/private
cd /var/tmp/glon-languages-acct-r4-stage/private
"$IC/glon" --http-bridge --host-bridge native \
  --http-cert "$IC/tests/https-g1/.cert/server.pem" \
  --http-bind 127.0.0.1 \
  --http-max-body 65536 \
  --http-root /var/tmp/glon-languages-acct-r4-stage/web \
  --io-root /var/tmp/glon-languages-acct-r4-stage/private \
  --allow-file-read --allow-file-write \
  /var/tmp/glon-languages-acct-r4-stage/app.glon
```

Copy `apps/glon-languages-accounts/app.glon` to the staging directory and
replace its `http/listen 8443` port if another port is needed.

## Migration and safety

- Existing `glon-l3-profiles-v1` profiles are never deleted.  Before the first
  account merge, a copy is written to `glon-l3-profiles-backup-<timestamp>`.
- If the account has no server rows, the browser profile is uploaded on first
  login.
- If the server already has rows, server progress wins on conflicts; a local
  lesson that is further ahead (completed, or a later slide) is kept and
  uploaded.  The local backup remains for recovery.
- Every lesson write carries the server's per-lesson version.  A 409 reloads
  and re-merges rather than overwriting newer progress.
- Progress is stored per course and stable lesson id.  The current course id
  comes from the existing `curriculum.json` (`COURSE.id`).

## Account management (GL-LANGUAGES-ACCOUNT-MANAGEMENT-01)

- `student/cloud.js` Account settings provides current/new/confirm password
  change with client/server validation, CSRF/session checks and removal of the
  old offline verifier; server clears must-change state and keeps current
  session while revoking other sessions.
- Temporary-password login and forced change screen hide progress and block
  sync/writes until changed; teacher `classroom/progress.html` resets issue a
  temporary password, revoke all existing sessions and require change next
  sign-in.
- API/schema/security review and isolated preview acceptance:
  `docs/design/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01.md`,
  `tests/account-management-01/acceptance.py`,
  `tests/account-management-01/browser.js`.
- Class enrolment candidate (`GL-LANGUAGES-CLASS-ENROLMENT-01`): `classroom/progress.html`
  adds class create/rename/archive/reactivate, assign/transfer/end enrolment,
  class selection on account creation, class/course filters and enrolment
  counts; `student/cloud.js` derives the course from session enrolment,
  preserves unsynchronised previous-course pending progress across transfers,
  blocks deleted/unassigned accounts with an explanatory message, and
  `patches/class-enrolment-app.js.patch` adds the locked panel wording. See
  `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01.md`. The 01A supplementary
  extension adds teacher grant/revoke supplementary self-study access per
  student; `student/cloud.js` lists primary + teacher-authorised supplementary
  courses as links (no general selector; one-course students keep the simple
  view), syncs each course separately with per-course pending/offline
  preservation across revocation/regrant; dashboard adds supplementary grant
  controls and historical progress course column. See
  `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01A.md`. Preview/deployment scripts
  follow `docs/design/GL-LANGUAGES-PREVIEW-ISOLATION-RULE.md` and use
  `scripts/glon_mutable_isolation.py`.
- Corrected pilot-11 candidate (`GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A`) adds
  atomic SQLite transactions, conditional verifier CAS, database-write failure
  injection coverage, unsynchronised-progress preservation through forced
  change, safe rollback for must-change accounts, pilot-10 baseline
  reconciliation and reproducible deploy/rollback scripts:
  `docs/design/GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A.md`,
  `tests/account-management-01a/`.

## Verification performed

- actual `learner.js` + `cloud.js` in Node and actual headless Chromium
  against the staging HTTPS service: local migration, lesson completion,
  daily review, SRS upload, version advance, logout, fresh-device restore of
  completion, position, items and history;
- actual published static tree: `/student/`, curriculum, bundle and audio all
  HTTP 200;
- Caddy staging: student routes require student auth, `/api/teacher/*`,
  `/classroom/*` and `/author/*` require teacher auth; the teacher API route
  reaches the backend only with the injected internal header;
- teacher progress page shows the migrated student and completion count.

## Before deployment: teacher header check (required)

The backend grants teacher access when `X-Glon-Teacher` is exactly `1` on
`/api/teacher/students`, `/api/teacher/progress` and `/api/teacher/backup`.
`patches/Caddyfile.template.patch` removes any client-supplied
`X-Glon-Teacher` from every request (`request_header -X-Glon-Teacher`, which
Caddy runs before the `handle` blocks) and sets it only in the teacher-auth
`/api/teacher/*` route (`header_up`).  This has been reviewed but **not yet
run against a real Caddy**; do so on the staging Caddy before deployment.
With STUDENT and TEACHER as `user:password` and SITE the staging URL:

```sh
# each must NOT return 200 with progress JSON
curl -sk -u "$STUDENT" -H 'X-Glon-Teacher: 1' "$SITE/api/teacher/progress"    # 401
curl -sk -H 'X-Glon-Teacher: 1' "$SITE/api/teacher/progress"                   # 401
for p in /api//teacher/progress /API/teacher/progress /api/teacher%2Fprogress \
         /api/x/../teacher/progress /api/teacher/progress/ /student/../api/teacher/progress; do
  curl -sk -u "$STUDENT" -H 'X-Glon-Teacher: 1' "$SITE$p"; echo " <- $p"
done
# the header is stripped on student routes: the backend sees no teacher
# header, so a student session still gets its own data only
curl -sk -u "$STUDENT" -H 'X-Glon-Teacher: 1' "$SITE/api/session"
# teacher access works only through the authenticated route
curl -sk -u "$TEACHER" "$SITE/api/teacher/progress"                            # 200
```

The backend itself listens on loopback only (`--http-bind 127.0.0.1`), so
the header cannot be sent to it directly from outside the host.

### Staging results, canonical runtime 2026-12-07

Run against Caddy v2.11.9 with the patched template, canonical commit
`7979586a`, `--http-bridge`, `server` profile and a fresh staging database:

- student + `X-Glon-Teacher: 1` on `/api/teacher/progress`: 401;
- anonymous + header: 401;
- student without header: 401;
- teacher: 200 with progress JSON;
- all tested path variants (`//`, case, `%2F`, `..`, trailing slash, `//`)
  with student + header: 401, never teacher JSON;
- logged-in student + header on `/api/session`: student session only;
- `/classroom/*` and `/author/*`: student 401, teacher 200;
- `/api/authoring/*`: student 401, teacher 200;
- published `/student/`, curriculum, lesson bundle and audio: 200.

Two matching fixes were required in staging:

1. **Canonical bridge header bound vs Caddy's forwarded header.** With the
   canonical runtime, a Caddy-proxied teacher POST could machine-halt in the
   bridge because Caddy added `X-Forwarded-For`. The patch now has
   `header_up -X-Forwarded-For` on the teacher API route. This is a Caddy
   config change, not a runtime change.
2. **Service-worker API caching.** `web/sw.js` cached same-origin API GETs,
   so a cached unauthenticated `/api/session` survived the login reload. The
   new `sw.js.patch` returns early for `/api/`; `cloud.js` also sends
   `cache: "no-store"`.

Actual headless-Chromium staging flow passed after these changes: UI login and
first-profile migration, real lesson completion from the existing player,
daily review rating, SQLite persistence, logout, second-browser completion/
position/SRS/history restore, teacher progress page, no page errors.

Known boundary: the backend itself trusts `X-Glon-Teacher: 1`; a direct
loopback request with that header and no session gets teacher JSON. It is bound
to `127.0.0.1` and is not reachable from outside the host. Keep it loopback-only
(and preferably firewall/SSH-tunnel access); do not expose port 8443/9445.

## Production sequence

1. Run the staging suite against a fresh temporary database.
2. Back up the live `users.db`/private directory and current Caddyfile.
3. Install the canonical binary (`make glon MODULES=http,sec,sqlite,loop
   MEM_PROFILE=server` at design/gpk-2-acct-r), app, static merge and
   Caddyfile; run it with `--http-bridge` and the default 32 transport workers.
4. Keep `data/publishing` authoritative: deploy the web files first, then run
   the existing GL-OPS-1 `python3 tools/sync-content.py` overlay.  The
   integration patches touch only `web/student/`, `web/classroom/` and
   `deploy/`; they do not replace curriculum, bundles, audio, teacher drafts
   or the publishing store.
5. Keep the existing shared student basic-auth layer during the first rollout.
6. Observe login rate limiting and account migration before removing the
   shared student authentication.
7. Roll back by restoring the Caddyfile and old binary; local browser profiles
   and the pre-merge backup remain intact.
