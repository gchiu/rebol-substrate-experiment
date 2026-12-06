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
- `patches/Caddyfile.template.patch` — teacher-only `/api/teacher/*` route with
  an internal `X-Glon-Teacher: 1` header.  The Glon app rejects teacher routes
  without that header even on loopback.
- `classroom/progress.html` and `patches/classroom-index.html.patch` — the
  teacher lesson-completion page and its Classroom link.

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
"$IC/glon" --host-bridge native \
  --http-cert "$IC/tests/https-g1/.cert/server.pem" \
  --http-bind 127.0.0.1 --http-threads 2 \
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

## Production sequence

1. Run the staging suite against a fresh temporary database.
2. Back up the live `users.db`/private directory and current Caddyfile.
3. Install the new `vps-32m` binary, app, static merge and Caddyfile.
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
