# GL-LANGUAGES-DEPLOYMENT-DOMAINS-01 — trusted preview paths and standing URL policy

Date: 2026-12-14
Status: standing policy adopted; preview content/path-isolation changes built
and verified on a loopback path fixture; operator-owned root Caddy route on
`preview.canto.tungjung.nz` remains to be applied/reloaded by the operator.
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

## 4. Live root-edge status and operator step

`/etc/caddy/Caddyfile` is root-owned mode 0600 and the root Caddy process is
operator-managed; this session can commit the additive snippet and verify the
path behavior on a loopback fixture, but cannot reload the root edge or claim
the trusted domain path is live until the operator applies the snippet to the
`preview.canto.tungjung.nz` site block, validates config, and reloads the root
Caddy. After operator reload, verify with an ordinary browser (no `-k`) that
the certificate is trusted, the corrected URLs work, the shared preview
`/student/` is unchanged, and recording/review endpoints require teacher auth.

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

**Remaining operator step:** `/etc/caddy/Caddyfile` is root-owned mode 0600
and root Caddy is operator-managed; this session could not edit/reload it. The
trusted `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`
URLs become live once the operator inserts
`integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy`
into the existing `preview.canto.tungjung.nz` site block (moving existing
site-wide shared preview auth/root/file_server into a final catch-all handle),
validates, reloads root Caddy, and verifies with an ordinary browser. Raw
IP/non-standard port URLs are no longer defaults in browser tests or active
docs; tests use domain-path defaults or loopback fixture overrides.
