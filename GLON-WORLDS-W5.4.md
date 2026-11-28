# Glon Worlds W5.4A — bounded image sharing

Date: 2026-11-28
Branch: `integration/glon-worlds-w5.1`
Base: `579a51216eb45609e0eaba9dfcaac0f0c299337d`
Status: implemented, audited and tested locally, **not deployed**
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)

## 1. Decision: native host extension (Option A)

W5.4A adds a dedicated bounded binary path inside the existing HTTPS host. It
does not raise the ordinary JSON request limit and does not change Caddy.

Option A was selected over a Caddy-assisted design (Option B) because Caddy's
normal reverse proxy only forwards bytes: it does not provide upload storage,
Glon session authentication, CSRF validation, image validation, quotas or
temporary-file cleanup. Option B would therefore still require a separate
upload/auth/storage component, plus a Caddy route and a second trust boundary
for the session database. That is more moving parts and a larger attack
surface for the same 1 GB VPS. The native extension reuses the existing loopback
service, session/CSRF logic and file permissions; Caddy remains an unchanged
TLS reverse proxy.

### Non-negotiable DoS limit

The ordinary request body limit remains **4,096 bytes** and the buffered
response limit remains **64 KiB**:

- `glon_http.h`: `GLON_HTTP_REQUEST_BODY_HARD = 4096`,
  `GLON_HTTP_RESPONSE_CAP = 64 KiB`.
- `glon_http.c` reads ordinary POST/PUT/PATCH bodies into a fixed bridge buffer
  and rejects larger declared bodies with **413** before dispatch.
- The body is copied into a Glon `STRING!`; allowing multi-megabyte bodies
  there would consume the managed heap and permit cheap memory/CPU denial of
  service. The 4 KiB limit is intentional and remains enforced for every
  ordinary JSON route, including `/api/messages`.

Only the exact `/api/images/upload/<token>` path uses the separate streaming
path. `tests/glon-worlds-w5.4/limits.py` and `media.py` both prove that
oversized ordinary and alternative-path requests still receive 413.

## 2. Upload protocol

1. **Prepare (bounded JSON, authenticated):** the browser sends
   `POST /api/images/prepare` with the session cookie and `X-CSRF-Token`.
   Glon authenticates the session, verifies CSRF, generates a 32-byte random
   token and asks the host to create a pending token through response headers.
   The host requires the CSRF request header and stores a one-time
   `media/pending/<64-hex>` file containing the CSRF value, user id and
   creation time. Pending files are bounded per user and globally.
2. **Upload (dedicated binary route):** the browser sends
   `PUT /api/images/upload/<token>` with the same CSRF header. The host checks
   the pending token and CSRF, enforces per-user/global concurrency and rate
   limits, then streams the body to `media/tmp/<token>.part`.
   `Content-Length` and `Transfer-Encoding: chunked` are both supported; both
   are stopped at 2 MiB and at the upload deadline. The body never enters the
   Glon managed heap.
3. **Validation and commit:** the host checks the actual bytes (PNG/JPEG/GIF/
   WebP signatures and structure), rejects malformed/truncated data, generates
   a server-side 32-hex attachment id and atomically renames the file to
   `media/<id>` plus a small `media/<id>.meta` sidecar. The pending token is
   deleted on every terminal path.
4. **Message reference:** the client posts the normal small JSON message with
   an optional `image` id. Glon validates the id shape and stores only
   `{"image":{"id":"…","url":"/media/…"}}` in the NDJSON record. No binary or
   base64 data is stored in the message log.
5. **Download:** `GET /media/<id>` is authenticated by Glon (session required).
   Glon returns a host-only `X-Glon-Media` response header; the host streams
   `media/<id>` with the stored image content type, exact length and safe
   headers. It never exposes a filesystem path to the client or the app.

## 3. Storage and resource limits

- Media root: `<io-root>/media`; in the pilot deployment this is
  `/var/lib/glon-worlds/media` (service user `glon-worlds`, mode 0700).
  `media/tmp` and `media/pending` are created and cleaned at startup.
- Maximum image: **2 MiB**.
- Default total media quota: **1 GiB**, adjustable with `--media-quota BYTES`.
  The quota is checked before commit; rejected uploads leave no temporary file.
- Simultaneous uploads: **4 globally**, **1 per user**.
- Pending tokens: **64 globally**, **8 per user**; TTL **10 minutes**.
- Prepare rate: **60/minute per user**; upload rate: **30/minute per user**.
- Upload deadline: **30 seconds**, in addition to CivetWeb's request timeout.
- The host uses a 16 KiB streaming buffer. Content validation temporarily holds
  at most one 2 MiB image per active upload (four active uploads worst case),
  all outside the Glon managed heap. Downloads stream in 16 KiB chunks.
- Temporary and pending files are swept at startup; interrupted uploads remove
  their temporary and active files immediately.
- Accepted formats: PNG, JPEG, GIF and WebP. SVG, HTML, executable content and
  unknown/truncated structures are rejected with 415. Downloads set
  `X-Content-Type-Options: nosniff`, `Content-Disposition: inline`, a private
  immutable cache policy and same-origin resource policy.

## 4. Files changed

- `glon_media.c`, `glon_media.h` — streaming upload, validation, pending-token
  binding, quotas, rate/concurrency limits, atomic storage, cleanup and bounded
  image streaming.
- `glon_http.c`, `glon_http.h`, `glon.c` — media-root/quota config, exact upload
  route interception before the ordinary body cap, prepare/response hooks, and
  media download hook. Ordinary 4 KiB/64 KiB paths are unchanged.
- `examples/glon-worlds-g3b/server.glon` — prepare route, authenticated media
  route, optional image references in messages, bounded id validation.
- `examples/glon-worlds-g3b/web/index.html` — file picker, client-side size/type
  checks, prepare/upload sequence, inline aspect-ratio image rendering, safe
  click-to-open link, no `innerHTML`.
- `Makefile` — `w5.4-media-test`, `w5.4-host-limit-test`, `w5.4-test`.
- `tests/glon-worlds-w5.4/limits.py`, `tests/glon-worlds-w5.4/media.py`.

## 5. Verified tests

Run on the local server with temporary data roots and non-production ports:

- `make w5.4-host-limit-test` → **W5.4_HOST_LIMIT PASS**.
- `make w5.4-media-test` → **W5.4A_MEDIA PASS**, covering:
  - ordinary 4 KiB 413 regression, including image content on non-upload paths;
  - session/CSRF enforcement for prepare and upload, CSRF-before-token-consumption;
  - PNG, JPEG, GIF and WebP upload, validation, storage and retrieval;
  - truncated/malformed/HTML/random rejection and temporary-file cleanup;
  - declared and chunked oversized uploads (413);
  - valid chunked upload;
  - unsupported declared content type (415);
  - single-use upload tokens;
  - interrupted upload cleanup, per-user simultaneous-upload limit and pending
    token bound;
  - message attachment references without binary/base64 in NDJSON;
  - two-client delivery and retrieval;
  - attachments and stale-pending cleanup across restart;
  - disk-quota rejection without temporary files;
  - browser source acceptance for bounded selection and safe image rendering.
- W0, W1, W2, W3, W4, W5 and W5.1 pilots: **PASS** (run with temporary port
  8550 because the live service owns 8443).
- `make w5.3-ui-test` → **W5.3_UI PASS**.
- `make test` → **exit 0**.
- `make profile-check` → **PASS (8 profiles)**.
- `./check-frozen-s1.sh` → **PASS** (frozen S1 `f90496c…` unchanged).

## 6. Pre-deployment security and concurrency audit (2026-11-28)

The audit inspected commit `2026196` and exercised real concurrent requests on
temporary data roots. Two confirmed blockers were fixed locally; the audit tests
were added to `tests/glon-worlds-w5.4/media.py`.

### Fixed blockers

1. **Prepare could destroy another user's active upload.** Every
   `/api/images/prepare` call ran the same sweep as startup, including
   `media/tmp`. A second user's prepare therefore unlinked an in-progress
   `<token>.part` file; the upload later failed at commit. The sweep is now
   split: `sweep_all_locked` (startup/shutdown only) removes temporary files,
   while `sweep_pending_locked` (prepare) removes only expired pending tokens.
   Regression: an upload is held open while another user prepares twice; the
   upload still returns 201 and its bytes are retrieved intact.
2. **Upload tokens were written to the persistent Glon access log.** The token
   path was logged verbatim when `--http-log` was enabled. The access log now
   records `/api/images/upload/<redacted>`. Regression: the log never contains
   a 64-hex upload token and contains the redacted route.

Defensive fixes made during the audit: null-safe token/id validation, rejection
of ambiguous `Content-Length` plus `Transfer-Encoding: chunked` framing before
the one-time token is claimed, and media prepare/serve hooks run only for
HTTP 200 app responses.

### Verified protections

- **Quota race:** two different users upload concurrently against a small
  media quota; exactly one receives 201 and one 507. No temporary file or
  over-quota final file remains.
- **Token race:** two simultaneous uploads with the same token produce exactly
  one 201 and one 403; only one image/meta pair exists.
- **Concurrency limits:** a fifth simultaneous upload across users receives
  429; a second upload for one user receives 429; both limits release cleanly.
- **Token lifetime:** an old pending token is rejected with 403 and removed;
  a replayed token is rejected with 403; CSRF mismatch does not consume the
  token and a correct retry succeeds.
- **Interrupted/chunked/slow:** interrupted declared uploads, an incomplete
  chunked upload with a full image chunk but no terminator, and an idle slow
  upload all leave no temporary or active file and do not publish media.
- **Oversize/malformed:** declared and chunked over-2-MiB uploads return 413;
  truncated, random, HTML and unsupported content return 415; ambiguous framing
  returns 400 without consuming the token.
- **Ordinary DoS limit:** oversized ordinary JSON and image bytes sent to
  non-upload paths still return 413; `/api/images/upload/` is the only path that
  can receive a larger body.
- **Retrieval:** images require a valid session; invalid/unknown ids return
  404; response type is the validated stored type with `nosniff`.

### Non-blocking limitations

- Temporary upload bytes are bounded by four active uploads × 2 MiB (about
  8 MiB) but are not counted against the media quota. Configure the quota well
  above 8 MiB (the 1 GiB default is safe).
- Caddy access logging, if enabled at the edge, may record the upload token in
  the URL. The token alone is insufficient (CSRF is also required). Redact the
  upload path in Caddy logging or disable that access-log field at deployment.
- Rate-limit and active counters are in-memory per process; they reset on
  restart. The observed test latency meant a sequential 31-upload run spanned
  more than the 60-second rate window; the per-user active=1 limit remains the
  primary burst control. A burst within one window is still rate-limited.
- A crash can leave a recent `.active` token file for up to the 10-minute TTL.
  It is not accepted as a pending token and contains no usable secret beyond
  the CSRF value; it only consumes one pending slot until swept.
- Media publication is an atomic rename of the image plus a separate metadata
  rename, with no fsync. A crash between the two renames can leave an
  unreferenced image, which is quota-bounded but not automatically collected.
- The upload route does not re-query the session database; it relies on the
  authenticated prepare plus the one-time token and CSRF. A stolen token+CSRF
  pair during the 10-minute window could upload one image.
- Concurrent uploads need `--http-threads > 1`; a slow upload occupies one
  worker. Windows quota/cleanup/concurrency behavior was not exercised here.

No remaining deployment blocker was found after the two fixes.

## 7. Post-deployment CSRF fallback correction

Symptom observed in the deployed browser: image selection appeared, but
`POST /api/images/prepare` returned `403 {"error":"csrf header required"}`.

Cause: the W5.1 fallback in `gw/auth-require-csrf` correctly accepts CSRF from
`X-CSRF-Token` or the bounded JSON body, but `gw/image-prepare` then re-read the
header through Glon's 16-header bridge window and rejected the request when the
browser's header had fallen outside that window. The error did not come from
upload transfer, message submission or polling; its exact string exists only in
`gw/image-prepare`.

Fix:

- `gw/image-prepare` no longer rechecks the bounded Glon header list. It runs
  only after `gw/auth-require-csrf` has validated the body/header CSRF.
- The app passes the already-validated session CSRF to the host in the internal
  `X-Glon-Media-CSRF` response header. The host filters that header from the
  client response and uses it to create the pending upload token; it falls back
  to the request header for compatibility.
- Upload transfer still requires the matching `X-CSRF-Token` header. The host
  reads CivetWeb's complete request header set, not the 16-header Glon bridge
  window, so a late browser header is still enforced.
- No change to CSRF validation, the 4 KiB ordinary JSON limit, the 64 KiB
  response limit, Caddy, the database or the browser UI.

Verified with a browser-like 20-header request placing `X-CSRF-Token` outside
the 16-header window, a body-only prepare request, a no-CSRF 403 check, and an
upload using the late header. `make w5.4-test`, W5.1 pilot, W5.3 UI, `make
test`, `make profile-check` and frozen S1 all pass after the fix.

Smallest safe production patch: install the new `glon` binary and
`examples/glon-worlds-g3b/server.glon`; restart `glon-worlds`. Do not reinstall
the UI, change the unit/quota/thread drop-in, touch users/messages/media or
Caddy for this correction. Rollback restores the previous `glon` and
`server.glon`, restarts the service, and leaves production data/media intact.

## 8. Remaining security limitations before deployment

- Image validation is structural, not a full decoder. It rejects malformed,
  truncated and non-image data, but it does not re-encode pixels or run an
  antivirus engine. Served bytes are always labelled with a validated image
  type and `nosniff`; SVG/HTML are not accepted.
- Inline images are CSS-scaled originals, not server-generated thumbnails. A
  full 2 MiB original may be downloaded for an inline view; deployment should
  keep the quota and consider a later thumbnail worker.
- Abandoned final images (upload succeeded but the message was never posted)
  are bounded by the disk quota but not yet garbage-collected. A later cleanup
  job should remove unreferenced media.
- Rate and active-upload counters are in-memory and per process; they reset on
  restart and assume one service process. Caddy edge rate limiting is not added.
- The upload token is a one-time bearer capability bound to CSRF; the upload
  route itself does not re-query the session database. Token (256-bit) plus
  CSRF (128-bit) theft during the 10-minute pending window would permit one
  upload. Explicit session revalidation on the upload route is a possible
  hardening step.
- Atomic rename is used for commit, but the media filesystem is not fsynced.
  Power-loss durability is not guaranteed (consistent with the existing
  application's persistence limitations).
- The default worker pool is one thread. Concurrent image uploads require the
  deployment to set `--http-threads` above 1; the single-thread default remains
  safe but serialises a slow upload with other traffic.
- Windows compile compatibility is preserved, but quota/cleanup and media
  concurrency tests were run on Linux only.
- Webpage previews/outbound fetch are deliberately deferred to W5.4B; no
  Chromium or outbound HTTP client was added.

## 9. Deployment requirements (not applied)

Do not deploy without explicit approval. The live Caddy configuration is
unchanged. On the VPS, as root:

```sh
set -euo pipefail
REPO=/home/developer/projects/glon-worlds-w3
install -d -m 0700 -o glon-worlds -g glon-worlds /var/lib/glon-worlds/media
# Build with the existing server profile:
make -C "$REPO" glon MODULES=file,http,sqlite,sec,task MEM_PROFILE=server-https
```

Then install the new `glon`, `server.glon`, `web/index.html` and `glon-lib`
libraries using the existing deployment procedure. Add a reviewed disk quota
(for example `--media-quota 5368709120`) and, if concurrent uploads are wanted,
`--http-threads 4` to the service `ExecStart`. Restart `glon-worlds` and verify:

1. ordinary oversized JSON still returns 413;
2. prepare requires login + CSRF;
3. each image format uploads and displays inline on desktop and phone;
4. image URLs require a session and survive a restart;
5. media quota/temporary cleanup behave as tested.

Rollback: restore the prior `glon`, `server.glon`, `web/index.html`, libraries
and service unit, then restart. No database schema changed. Keep or archive
`/var/lib/glon-worlds/media`; old messages containing `image` fields remain
readable as text by the previous UI, but the previous server will not serve the
new image route.

OpenViking must be updated with this record and read back after the local commit.
