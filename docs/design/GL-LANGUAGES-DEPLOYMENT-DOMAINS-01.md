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

## 6. Operator activation and rollback runbook

The route helper is committed at
`integrations/glon-languages-card-lessons/tools/prepare-preview-caddy-route.py`.
It never edits `/etc/caddy/Caddyfile`; it writes a candidate and prints the
diff. For the historical simple `preview.canto.tungjung.nz` block it moves the
shared `basic_auth`/`root`/`file_server` (and shared redirect/header) into a
final catch-all `handle { ... }` so existing preview behaviour is preserved
while the experimental path handlers run first.

```sh
REPO=/home/graham/repos/glon-acct-r
SNIPPET="$REPO/integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy"
HELPER="$REPO/integrations/glon-languages-card-lessons/tools/prepare-preview-caddy-route.py"
CADDY=/home/graham/.local/bin/caddy
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP="/etc/caddy/Caddyfile.pre-vocab-path-$STAMP"

# 1. Back up and inspect.
sudo cp -a /etc/caddy/Caddyfile "$BACKUP"
sudo sha256sum /etc/caddy/Caddyfile "$BACKUP"
sudo awk '/^[[:space:]]*(https?:\/\/)?preview\.canto\.tungjung\.nz[[:space:]]*\{/{f=1} f{print} f&&/^}$/{exit}' /etc/caddy/Caddyfile

# 2. Prepare candidate only (prints diff; root Caddyfile unchanged).
sudo python3 "$HELPER" --input /etc/caddy/Caddyfile --snippet "$SNIPPET" --output /etc/caddy/Caddyfile.new
sudo diff -u /etc/caddy/Caddyfile /etc/caddy/Caddyfile.new || true

# 3. Validate candidate.
sudo "$CADDY" validate --config /etc/caddy/Caddyfile.new --adapter caddyfile
sudo systemctl is-active glon-languages-caddy.service
ss -ltnp | grep -E '127\.0\.0\.1:(9481|9482)\b'

# 4. Install candidate and reload gracefully; record MainPID/NRestarts before/after.
BEFORE_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
BEFORE_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)
sudo install -o root -g root -m 0600 /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new
sudo systemctl reload glon-languages-caddy.service
sleep 1
AFTER_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
AFTER_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)
echo "Caddy MainPID $BEFORE_PID -> $AFTER_PID; NRestarts $BEFORE_RESTARTS -> $AFTER_RESTARTS"
sudo systemctl is-active glon-languages-caddy.service
```

If `systemctl reload` fails, the old config remains active and the service is
still running; do not run a blind restart during active sessions. The unit
uses `caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile`; inspect
`sudo journalctl -u glon-languages-caddy -n 80 --no-pager` and the Caddy admin
endpoint/socket before retrying. If a restart is the only option, schedule it
and re-verify all shared/production checks below immediately afterwards.

Rollback:

```sh
sudo install -o root -g root -m 0600 "$BACKUP" /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new
sudo "$CADDY" validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload glon-languages-caddy.service
systemctl show glon-languages-caddy.service -p ActiveState -p NRestarts -p MainPID
```

Live verification and rollback checks are also described in the operator
handoff commands.
