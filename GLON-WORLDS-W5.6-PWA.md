# Glon Worlds — PWA support (W5.6-PWA, Caddy-served revision)

Status: revised implementation tested on branch `ci/glon-worlds-pwa`; package
staged and verified on `glon-server`; **not deployed**. Production runs W5.6
(`ad1a9d27`) and is healthy.

## 1. Failed deployment investigation

Facts gathered on `glon-server`:

- Production was restored to W5.6: `server.glon` `f959e7d9…`, UI
  `7d1017e8…`, binary `b694c74`; service active, restarted at 02:31:06Z.
- The rollback bundle `/var/backups/glon-worlds-w5.6-pwa-20261129023105`
  exists; the install and rollback therefore ran.
- Backup at 02:31:05 and the service start at 02:31:06 indicate the script
  failed within about a second and rolled back.
- The previous installer restarted `glon-worlds` and immediately curled the new
  routes through Caddy. Caddy returns 502 while the upstream is restarting.
- Reproduction on the production host with the production binary:
  - PWA app: listens in **367 ms**, then serves `/manifest.webmanifest`,
    `/sw.js` and `/icons/icon-192.png` correctly.
  - Live app: listens in **183 ms**.
  So the first post-restart request can land in the 502 window; the script had
  no retry and treated that as failure.
- Site capacity is **not** the cause: the W5.6 app uses 537 of 640 sites; the
  PWA server change added two functions (~539). No capacity pressure existed.
- File permissions and runtime errors are not supported: the reproduced app
  served all three routes with the production binary; installed files were
  readable by `glon-worlds`.
- Limitation: `developer` cannot read the systemd/Caddy journal, so the exact
  log lines are unavailable. The timing evidence and reproduction are
  consistent with a startup race, not a code defect.

Conclusion: the 502 most likely came from Caddy proxying during the app
restart, and the old script's immediate, non-retrying verification triggered a
rollback. The revised design removes the app change and the restart entirely.

## 2. Revised architecture

- The manifest, service worker and icons are served **directly by Caddy** from
  `/var/www/glon-worlds/pwa/`; the Glon app and `server.glon` are unchanged.
- `index.html` keeps the manifest link, theme colour, Apple meta and worker
  registration; it is read per request, so no Glon restart is needed.
- Caddyfile: `handle` blocks for the exact PWA paths, then the existing
  loopback reverse proxy. The existing `/api/users*` edge block is preserved
  as `handle @admin { respond 404 }`.
- No application API, auth, database or Caddy TLS change.

## 3. Caddy routing verification (on `glon-server`, temporary instance)

A temporary Caddy 2.6.2 instance on 127.0.0.1:8088/8090 with the new config
(proxying to the live app on 8443) produced:

| Path | Result |
|---|---|
| `/manifest.webmanifest` | 200 `application/manifest+json` |
| `/sw.js` | 200 `text/javascript; charset=utf-8`, `Cache-Control: no-store` |
| `/icons/icon-192.png` / 512 / maskable | 200 `image/png`, `Cache-Control: public, max-age=3600` |
| `/` and `/index.html` | 200 `text/html` (proxied) |
| `/api/messages` | 401 (proxied) |
| `/media/<32hex>` | 401 (proxied) |
| `/api/users`, `/api/users/disable` | 404 at Caddy (edge block preserved) |
| Icon bytes | identical to the staged file |

The temp instance and config were removed; the system Caddy was not changed.

## 4. Service worker policy (unchanged)

Versioned cache `glon-worlds-static-w5.6.1-pwa-1`; precaches the public shell,
manifest and icons only. Navigation is network-first and not cached at runtime.
`/api/*`, `/media/*`, `/sw.js`, non-GET and cross-origin are never intercepted.
Activation deletes older caches. No authenticated data, tokens, messages or
media are cached.

## 4a. Static shell delivery (W5.6.1-PWA r3)

The production hang was traced to the app serving the 55–60 KiB UI shell through
400-byte `io/read` replies: `io/reply` expression parsing, `s/+` accumulation
and the HTTP bridge lock made one page load cost 11–14 s of owner time and
block every API request.  The fix removes the app from the public shell path:

```caddy
@shell {
	method GET HEAD
	path / /index.html
}
handle @shell {
	root * /var/www/glon-worlds/pwa
	file_server { index index.html }
	header Cache-Control "no-store"
	header X-Content-Type-Options "nosniff"
}
```

- `/` and `/index.html` are served from
  `/var/www/glon-worlds/pwa/index.html` (the same W5.6.1-PWA shell installed for
  the app fallback); the app keeps `/` for direct/loopback use.
- GET/HEAD only; other methods fall through to the Glon proxy and keep the
  app's existing 405.  The admin 404, manifest, worker, icon and API/media
  routes are unchanged.
- No Glon binary/app/DB/API change and no Glon restart; Caddy is reloaded.
- The shell and the worker precache use the same file: `CACHE_VERSION` is
  `w5.6.1-pwa-1`, and `/` + `/index.html` are both precached by hash-identical
  files.
- Measured locally against the production-equivalent backend (Caddy 2.6.2):
  backend-served `/` 14.49 s before; Caddy static `/` 0.5–0.9 ms; 50 concurrent
  `/` 30 ms wall with 0.000 s owner CPU; mixed `/`, `/index.html` and
  `/api/auth/session` pages ≤39 ms while the owner handled the API.
- Test: `tests/glon-worlds-static-shell/static_shell.py` validates the exact
  Caddyfile, routing/headers, shell hashes, PWA precache, 50 concurrent pages,
  owner CPU and API/auth/media/admin behaviour.

## 5. Tests (local)

`tests/glon-worlds-w5.6-pwa/pwa.py` (`W5.6_PWA PASS`): manifest/icons/index,
the static shell and Caddy routes, the W5.6.1 quotation renderer and its call site in the PWA shell, unchanged
`server.glon` (no PWA routes), Caddyfile markers, the app serving the UI while
PWA paths 404, API/media 401, 4 KiB 413, and the Node worker harness (including
old-cache deletion and the offline shell after an update). `tests/glon-worlds-w5.6-pwa/caddy_routes.sh` reproduces
the routing table above on a host with Caddy.

Regressions: W5.1, W5.3, W5.4B, W5.5, W5.6, `make test`, 8 profile checks and
frozen S1 pass.

## 6. Deployment (not applied)

1. Root on `glon-server`; verify the package SHA-256 and `SHA256SUMS`.
2. Back up `/etc/caddy/Caddyfile`, the `/opt` UI copy and the served
   `/var/lib/glon-worlds/web/index.html`.
3. Install the PWA files to `/var/www/glon-worlds/pwa/`, replace the UI, and
   install the validated Caddyfile.
4. `systemctl reload caddy` (no Glon restart); the app stays up.
5. Verify the route table, API 401, media 401, 4 KiB 413, `/api/users` 404 and
   the worker headers through Caddy.
6. Rollback: restore the Caddyfile and both UI copies, remove
   `/var/www/glon-worlds/pwa`, reload Caddy. No data change.

## 7. Browser compatibility

Android Chrome/Edge/Samsung installable; iOS/iPadOS Safari 16.4+ uses the Apple
meta/apple-touch-icon; Windows/macOS Chrome and Edge installable; HTTPS
required (Caddy). Offline shows the public shell; authenticated data requires
the network by design.

## 8. Security notes

The worker caches only public shell/icons; API/media are bypassed and remain
`no-store`; the public shell contains no user data; no tokens or invitation
codes are in URLs or Cache Storage. Logout/session expiry clears in-memory
state and posts `private-clear`.

## 9. W5.6.1 quotation-renderer integration

The Markdown-aware reply quotation renderer from `99e7aefc` is integrated into
this PWA shell.  It is browser-only: `server.glon`, the binary, the reply
snapshot format and the schema are unchanged.  The PWA shell keeps its
manifest link, theme/apple metadata, standalone display, service-worker
registration and `private-clear` message.

`CACHE_VERSION` was bumped from `w5.6-pwa-1` to `w5.6.1-pwa-1` in the same
change.  Update path for an installed client:

1. Navigation is network-first, so an online launch loads the new shell
   immediately.
2. The worker is re-fetched (Caddy serves `/sw.js` with `no-store`);
   `register().update()` runs on load and on visibility change.
3. The new worker installs its versioned cache with `cache: "reload"`,
   `skipWaiting()`s and claims clients; activation deletes every cache whose
   name is not `glon-worlds-static-w5.6.1-pwa-1`.
4. Offline navigation falls back to the newly precached `/index.html`, never
   the old shell.

The Node harness seeds an old `glon-worlds-static-w5.6-pwa-1` cache with a
stale shell, runs the new worker, and fails if the old cache survives, if the
new shell is not the match, or if offline navigation still returns the stale
shell.

## 10. Manual acceptance (pending)

Install on Android/iOS/Windows and verify standalone launch, logout cache state
and one update across `w5.6-pwa-1` -> `w5.6.1-pwa-1` on a real device.
