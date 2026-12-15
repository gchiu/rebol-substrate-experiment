# GL-LANGUAGES-DEPLOYMENT-DOMAINS-01 — trusted preview paths and standing URL policy

Date: 2026-12-14
Status: standing policy adopted; preview content/path-isolation changes built
and verified; operator activated the trusted `preview.canto.tungjung.nz` route
with SIGUSR1 on 2026-12-14/15 and live domain acceptance passed. Preview
teacher credential rotated; root hash activation and proposed systemd
ExecReload correction await operator action.
Branch: `vocabulary-01`
Build: `20261214-preview-path-01`

## 1. Standing policy

The authoritative rule is now §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
(version 1.1), also summarized in `AGENTS.md` and OpenViking
(`viking://resources/glon-languages/glon-languages-deployment-domain-policy.md`).

- All browser-facing development, preview and evaluation URLs use
  `https://preview.canto.tungjung.nz/...` on standard HTTPS port 443 with a
  publicly trusted certificate.
- Existing shared preview remains at `https://preview.canto.tungjung.nz/student/`
  and its existing paths/functionality are preserved.
- Experimental features are path-isolated under
  `https://preview.canto.tungjung.nz/experimental/<feature>/`.
- All teacher and student interfaces require trusted HTTPS; no self-signed
  certificate warnings or `-k` instructions for users.
- Never expose raw IP addresses (`160.30.240.168`) or non-standard ports
  (`9481`, `9466`, `9456`, `9470`, etc.) to teachers or students.
- `https://learn.tungjung.nz/` is production-only; no dev/preview/evaluation
  flows are hosted there.
- Loopback/high-port listeners are internal backends/test fixtures only.

## 2. Corrected domain-based URLs

```text
Evaluation landing page:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/

Normal lesson (61 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal

Fast lesson (53 cards):
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast

Teacher pronunciation review:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/

Teacher missing-audio recording:
  https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html

Shared curriculum preview (preserved):
  https://preview.canto.tungjung.nz/student/

Production only (never development/evaluation):
  https://learn.tungjung.nz/student/
```

## 3. Path routing and isolation

Internal backends remain loopback-only (not user URLs):

- Preview backend Caddy: `https://127.0.0.1:9481` serving
  `/var/tmp/glon-fsi-vocab-01-preview` (repo copy:
  `vocabulary/evaluation/Caddyfile`).
- Pronunciation review/recording API: `127.0.0.1:9482`.

Additive root-edge routes (repo file:
`integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy`)
are inserted inside the operator-owned `preview.canto.tungjung.nz` site block:

- `/experimental/vocabulary-01/pronunciation-review/api/recording/*` →
  teacher basic auth only, strip client `X-Glon-Recording-Auth`, strip path
  prefix, proxy to `127.0.0.1:9482` with `X-Glon-Recording-Auth: teacher`.
- `/experimental/vocabulary-01/pronunciation-review/api/*` → preview/teacher
  auth, strip prefix, proxy to `127.0.0.1:9482`.
- `/experimental/vocabulary-01/*` → preview/teacher auth, strip prefix, proxy
  to the loopback preview backend `https://127.0.0.1:9481` (internal TLS
  transport verification skip is loopback-backend only).
- Existing shared preview routes (`/student/`, `/audio/`, `/bundles/`, etc.)
  remain on the shared release root and unchanged. If the existing root site
  block has site-wide `basic_auth`/`root`/`file_server`, move that shared
  configuration into a final catch-all `handle { ... }` so path-specific
  experimental handlers run first.

Frontend and API path-isolation changes:

- `evaluation/index.html` links are relative (`../student/`, `../pronunciation-review/`)
  and displayed URLs use the trusted domain path.
- `pronunciation-review/index.html` and `record.html` use relative API fetch
  URLs (`api/state`, `api/decision`, `api/recording/...`), relative page links,
  and path-scoped reviewer storage keys.
- `pronunciation-review/server.py` returns relative audio/draft/published URLs
  (`../audio/...`, `api/recording/...`) so they resolve under the
  `/experimental/vocabulary-01/` prefix as well as at the loopback backend root.
- Student/lesson preview assets already use relative paths; `register-sw.js`
  now registers `sw.js` relative to its script location with a path-scoped
  scope, and `sw.js` uses a scope-specific cache prefix
  (`glon-path-experimental_vocabulary_01-*`) so shared preview cache is not
  deleted and the shared preview service worker cannot delete the experimental
  cache.
- `version.js` adds a transparent `Storage.prototype` namespace for
  `/experimental/<feature>/` pages (`glon-scope:<tag>:<key>`), so same-origin
  localStorage/sessionStorage at `/student/` is not overwritten; shared preview
  at root is unchanged.

## 4. Live root-edge status

Activated 2026-12-14/15 by the operator: the committed snippet was inserted
into the root `preview.canto.tungjung.nz` block and Caddy reloaded with
`SIGUSR1` (Caddy v2.11.9, `admin off`, MainPID `1181096` preserved,
`NRestarts=0`). Live trusted-path acceptance passed; see
`docs/design/GL-LANGUAGES-CADDY-SIGUSR1-RELOAD-01.md` for evidence.
`systemctl reload` via the old `caddy reload` ExecReload fails with status 1
because admin is off; `SIGUSR1` is now the standard graceful reload
(§10.8 of the release policy). The proposed `ExecReload=/bin/kill -USR1 $MAINPID`
unit correction is committed for operator approval.

## 5. Verification

Verified on build `20261214-preview-path-01` using an HTTPS loopback
`/experimental/vocabulary-01/` path fixture (same path-stripping/auth/API
routes as the root snippet) plus self-contained teacher-audio path fixture:

- `TEACHER_AUDIO_UI_OK` — path-prefix fixture; Record/Stop/Listen/Re-record,
  Save & Next, draft Approve & publish, published audio fetched 200 from
  `../audio/...` under the path, draft re-record/discard; shared `/student/`
  remains served; shared preview storage value preserved while experimental
  storage is namespaced (`glon-scope:experimental_vocabulary-01:...`);
  service-worker scope is `.../experimental/vocabulary-01/`, not `/`.
- `EVAL_UI_OK` — evaluation page has no raw IP/high-port URL; corrected
  domain-based direct links work; normal 61 and fast 53 track direct links and
  in-lesson switch pass under the path prefix.
- `PRONUNCIATION_REVIEW_UI_OK` — 64 groups, highlights, relative `../audio/`
  URL resolves under `/experimental/vocabulary-01/audio/`, relative record
  link present, no IP/high-port in HTML.
- `PRONUNCIATION_REVIEW_API_OK`, `TEACHER_AUDIO_API_OK`,
  `VOCAB_ACCEPT_OK`, `SLIDE39_OK`, `CONSTRUCTED_ANSWERS_OK`, `AUDIT_OK`,
  `JYUTPING_VALIDATION_OK`.
- `player-vocab-01e.patch` dry-run applies cleanly with `patch -p2` to the
  base preview release; the additive root path snippet validates in Caddy.
- Live isolated backend is clean (scope 22, missing 8, drafts 0, approved 0)
  and bound to loopback only; shared preview/pilot processes and files were
  not changed.

**Live verification and remaining operator actions:** the root route is live
on trusted 443 (see `GL-LANGUAGES-CADDY-SIGUSR1-RELOAD-01.md`). The rotated
preview teacher credential is active on the loopback backend, but the
root-owned `/etc/caddy/Caddyfile` still needs the committed teacher-hash
replacement + SIGUSR1 activation before inviting the teacher. The proposed
systemd `ExecReload=/bin/kill -USR1 $MAINPID` unit correction awaits operator
approval. Raw IP/non-standard port URLs are no longer defaults in browser tests
or active docs; tests use domain-path defaults or loopback fixture overrides.

## 6. Operator activation, rotation and rollback runbook

Use the maintained runbook:
`docs/design/GL-LANGUAGES-PREVIEW-CADDY-ACTIVATION-01.md`.

- Standard graceful reload: `sudo kill -USR1 "$(systemctl show glon-languages-caddy.service -p MainPID --value)"`
  (preserve PID/admin off; never restart when SIGUSR1 suffices).
- Proposed systemd correction:
  `integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1`
  (`ExecReload=/bin/kill -USR1 $MAINPID`) pending operator approval.
- Root teacher credential hash activation/rollback commands are in the runbook;
  the new secret is stored only in mode-0600
  `/home/graham/glon-languages/private/.preview-teacher-password` outside Git.
- Rollback uses the latest `/etc/caddy/Caddyfile.pre-vocab-path-*` backup,
  validates it, installs mode 0600, and reloads with SIGUSR1 (no restart).
