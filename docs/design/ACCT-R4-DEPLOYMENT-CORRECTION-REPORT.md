# ACCT-R4 deployment procedure correction report

Date: 2026-12-07
Repository: `/home/graham/repos/glon-acct-r`
Branch: `integration/glon-languages`
Report commit: `a130cb4`
Status: **staging verification only. No production deployment, restart, data
change or push.**

Only one file changed in `a130cb4`:

```text
docs/design/ACCT-R4-DEPLOYMENT-PROCEDURE.md
```

No runtime source, accounts application, lesson content, audio, authoring data,
Caddy service or production file was modified. No additional clone or worktree
was created.

---

## 1. Scope

The tested integration remains canonical runtime `7979586a` plus integration
commit `d8b4f35`. This report covers the deployment-procedure corrections and
the staging verification of the corrected package.

Verification environment:

- staging backend: `127.0.0.1:9445`
- staging Caddy: `https://127.0.0.1:9446`
- release tree: `/var/tmp/acct-r4-release-verify-20261207T010243Z`
- rollback rehearsal: `/var/tmp/acct-r4-rollback-rehearsal`
- production Caddy, Glon and authoring worker were not restarted

---

## 2. Issue 1 — missing static files

The previous procedure copied `cloud.js` and `classroom/progress.html` into
`$REL/web/` but installed from `$REL/web.live/`, which did not contain them.

The corrected procedure:

1. Builds a fresh staging tree with `install-staging.sh`.
2. Creates one final static release tree, `$REL/web.live`.
3. Copies `cloud.js` to `web.live/student/cloud.js`.
4. Copies `classroom/progress.html` to `web.live/classroom/progress.html`.
5. Applies the existing patches to `web.live`.
6. Verifies `diff -qr "$STAGE/web" "$REL/web.live"` prints nothing before the
   build-version bump.
7. Installs only HTML/JS from `web.live` with a `tar` file list, because the
   host has no `rsync`.
8. Checks after install that both new files exist, the service worker bypasses
   `/api/`, `app.js` calls `Cloud.start()`, and `index.html` versions
   `cloud.js`.

The old `$REL/web` tree no longer exists.

### Actual result

A release built with the corrected commands was byte-identical to a fresh
`install-staging.sh` tree before the version bump:

```text
diff -qr "$STAGE/web" "$REL/web.live"
(no output)
```

The final release tree contained:

```text
web.live/student/cloud.js
web.live/classroom/progress.html
web.live/sw.js
web.live/student/index.html
web.live/student/app.js
web.live/classroom/index.html
```

The `tar` install method was exercised in the rollback rehearsal; both new
files were installed and served.

---

## 3. Issue 2 — Caddy restart and rollback

Production’s Caddy template sets `admin off`. Therefore `caddy reload` cannot
reach the admin API, and the unit’s `ExecReload` cannot work. The previous
procedure’s `systemctl reload` step was invalid.

### Actual reload failure

Against the running staging Caddy:

```text
sending configuration to instance: performing request:
Post "http://localhost:2019/load":
dial tcp [::1]:2019: connect: connection refused
```

### Corrected deployment sequence

1. Install the prepared template.
2. Run `setup-caddy.sh` to render `/etc/caddy/Caddyfile`.
3. Run `caddy validate`.
4. If validation fails, restore `$BK/Caddyfile.system`, restart Caddy with the
   old configuration, and stop the deployment.
5. If validation succeeds, run
   `systemctl restart glon-languages-caddy.service`.
6. If the restart leaves the unit inactive, restore `$BK/Caddyfile.system` and
   restart again.

The procedure notes that `setup-caddy.sh` uses `systemctl enable --now`, which
does not restart an already-running service.

### Corrected rollback sequence

Rollback restores `$BK/Caddyfile.system`, validates it, and restarts Caddy. It
never uses reload.

### Actual validation result

A deliberately malformed Caddyfile was rejected:

```text
syntax error: unexpected token 'x', expecting '}'
```

The previous Caddyfile validated successfully:

```text
Valid configuration
```

The staging proxy was then started with the validated previous configuration
and served the site.

The exact `systemctl restart` command was not executed against production
because production must remain untouched. The equivalent process restart and
configuration validation were exercised in staging.

---

## 4. Issue 3 — existing authoring functionality

The existing authoring backend is a separate worker:

- `glon-authoring.service`
- `127.0.0.1:8444`
- Caddy route `/api/authoring/*`
- Caddy adds `X-Glon-Authoring: 1`

Caddy matches `/api/authoring/*` before the generic Glon handler and proxies
directly to that worker. The new `accounts.glon` only handles
`/api/login`, `/api/logout`, `/api/session`, `/api/sync`, `/api/lesson` and the
teacher account/progress routes. `/author/` is a static file served through the
Glon `--http-root`, not an accounts route.

### Actual routing checks

Through Caddy:

| Request | Result |
|---|---|
| `/api/authoring/health`, teacher | `200` with worker JSON |
| `/api/authoring/lessons`, teacher | `200` with lesson list |
| `/api/authoring/units`, teacher | `200` |
| `/api/authoring/health`, student | `401` |
| `/author/`, teacher | `200` |
| `/author/`, student | `401` |
| `/classroom/`, teacher | `200` |
| `/classroom/`, student | `401` |

Direct checks:

| Request | Result |
|---|---|
| accounts app on `8443`, `/api/authoring/health` | `404` — it does not intercept the authoring API |
| authoring worker on `8444`, no internal header | `403` |
| authoring worker on `8444`, with `X-Glon-Authoring` | `200` |

The procedure now includes these as read-only acceptance tests. It also backs
up `glon-authoring.service` and `.env.authoring`.

No lesson generation, publish, approval or authoring write was performed.

---

## 5. Release-package verification

### Static release tree

Before the build-version bump, the release tree was identical to the staging
tree. After the bump, only HTML/JS files differed. All non-HTML/JS files were
identical to the current production web tree.

### Content preserved

| Item | Result |
|---|---|
| `student/curriculum.json` hash | `0a6db3d8921eb14d8047b7482de0f0615eb82e33baac95098375d3a12f0c9b99` |
| lesson bundle hash | `581608d04c1447e09025fb3a6d9e6956d98f6fecf6824398ccf44e11a1a2be22` |
| audio files | 486 before, 486 after |
| audio manifest hash | `3376fc6287c2483499c527e9691916c96060315ae2d248388c59ff251498108b` |

The deployment copies only HTML/JS. It does not copy `curriculum.json`,
bundles, audio, authoring content or `data/publishing/`.

---

## 6. Browser flow against the final bumped package

Headless Chromium through staging Caddy, using the actual Cantonese student
application:

| Check | Result |
|---|---|
| UI login and first-profile migration | PASS |
| Real lesson opened and completed | PASS |
| Review items created | PASS |
| Daily review card shown | PASS |
| Daily review rating recorded | PASS |
| Server stored lesson completion | PASS |
| Server stored review/SRS state | PASS |
| Logout revoked the session | PASS |
| Second browser restored completion and position | PASS |
| Second browser restored SRS items and review history | PASS |
| Teacher progress page showed the student | PASS |
| Browser page errors | none |

The tested student was `user9` in a fresh staging database. The final
version-bumped `web.live` tree was the web root used for this run.

---

## 7. Teacher authentication through Caddy

The release Caddy template is the same patched template used for the canonical
staging run. Re-confirmed on the final package:

| Request | Result |
|---|---|
| student + `X-Glon-Teacher: 1` → `/api/teacher/progress` | `401` |
| anonymous + `X-Glon-Teacher: 1` → teacher route | `401` |
| student without header → teacher route | `401` |
| teacher credentials → teacher route | `200` |
| logged-in student + header → `/api/session` | student session only |

All tested path variants with student credentials plus the header returned
`401`:

```text
/api//teacher/progress
/API/teacher/progress
/api/teacher%2Fprogress
/api/x/../teacher/progress
/api/teacher/progress/
/student/../api/teacher/progress
/api/teacher//progress
/api/teacher/%2e%2e/teacher/progress
```

Published content remained available:

```text
/student/                                200
/student/curriculum.json                 200
/bundles/progressive-cur-routine.glon    200
/audio/canto-first-greeting-1.wav        200
```

---

## 8. Rollback rehearsal

A staging rehearsal used a copy of the current production app directory and the
documented backup and restore commands.

### Backups

Created and listed successfully:

```text
bin.tar.gz
web.tar.gz
deploy.tar.gz
SHA256SUMS
Caddyfile.system
```

### Restore

- restored old runtime and `server.glon`
- restored old web tree
- removed the two integration-only files
  (`student/cloud.js`, `classroom/progress.html`)
- restored the old deploy files and rendered Caddyfile
- validated and started the old configuration

### Actual results

| Check | Result |
|---|---|
| Restored web tree identical to production web | yes |
| Restored `bin/glon` hash | matched production |
| Restored `server.glon` hash | matched production |
| Old `/student/` | `200` |
| Old `/student/curriculum.json` | `200` |
| Old lesson bundle | `200` |
| Old audio | `200` |
| Old `/author/`, teacher | `200` |
| Old `/author/`, student | `401` |
| Old `/classroom/`, teacher | `200` |
| Old `/classroom/`, student | `401` |
| Old `/api/authoring/health`, teacher | `200` |
| Old `/api/authoring/health`, student | `401` |
| Account database retained | yes |

No production data or service was touched.

---

## 9. Production state

After verification:

- `glon-languages.service`: active
- `glon-languages-caddy.service`: active
- `glon-authoring.service`: active
- production `127.0.0.1:8443` and `127.0.0.1:8444`: listening
- production start timestamps unchanged from 2026-12-06
- staging ports `9445`/`9446`: stopped

No deployment was made.

---

## 10. Remaining blockers and caveats

1. **Loopback teacher-header trust remains.** The accounts backend accepts
   `X-Glon-Teacher: 1` directly on loopback. Caddy strips client-supplied
   copies and adds the header only after teacher basic auth. The backend must
   remain bound to `127.0.0.1`; do not expose port `8443`. A stronger
   application-level teacher credential is a separate change.
2. **Exact systemd restart not exercised on production.** Production was kept
   untouched. The Caddyfile was validated, and an equivalent process restart
   was exercised in staging. After approval, the operator must run the
   documented `systemctl restart` and confirm the unit is active.
3. **Caddy restart causes a brief outage.** With `admin off` there is no
   graceful reload path.
4. **Live post-deploy acceptance is still required.** The staging browser,
   teacher-isolation, authoring and content checks must be repeated against
   `canto.tungjung.nz` after an approved deployment.

---

## 11. Minimum deployment requirements

1. Use canonical `7979586a` plus integration `d8b4f35` and the corrected
   procedure in `a130cb4`.
2. Build with `make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server`.
3. Use the final `$REL/web.live` tree; ensure `student/cloud.js` and
   `classroom/progress.html` are installed.
4. Install static changes with the `tar` file-list method; run
   `python3 tools/sync-content.py`.
5. Keep the backend loopback-only and use `--http-bridge`, `--http-root`,
   `server` profile and the existing TLS certificate.
6. Render and validate the Caddy template, then **restart** Caddy. Keep
   `$BK/Caddyfile.system` available for restore.
7. Leave `glon-authoring.service` and `127.0.0.1:8444` running and unchanged.
8. Run the authoring, teacher-isolation, browser and content checks in the
   procedure after deployment.

No production deployment has been made.
