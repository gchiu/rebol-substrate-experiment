# GLON-WORLDS-W5.1 — Live CSRF Header Fix

Date: 2026-11-28
Branch: `integration/glon-worlds-w5.1`
Base: `0af12b251bf8d25671e782a13585656ba6cfbef5`
Live deployment: `https://worlds.tungjung.nz` (not redeployed by this commit)
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

## Symptom

Real-browser message sending failed with:

```json
{"error":"csrf token required"}
```

Registration and login worked.

## Verified cause

The HTTP bridge exposes at most **16 request headers** to Glon
(`GLON_HTTP_MAX_REQUEST_HEADERS 16`). A browser request through Caddy includes
enough headers that `X-CSRF-Token` arrives after the 16-header window. The
`Cookie` header is early enough for authentication, but the CSRF header is
dropped, so `gw/auth-require-csrf` saw no token.

- The live browser asset is byte-identical to the repository asset at
  `0af12b2` (same SHA-256), and it does store the login/session `csrf` value and
  send `X-CSRF-Token`.
- Login and `/api/auth/session` responses include `csrf`; the server-side header
  check and constant-time comparison are correct when the header is visible.
- Caddy forwards custom headers; the loss occurs at the fixed bridge header
  window, not in Caddy.
- Reproduced locally on an alternate port with browser-like headers and CSRF
  last: 0–1 extra headers succeeded, 2+ returned `csrf token required`; omitting
  CSRF also returned 403.
- Raising the header cap was tested but exposed a separate header-heavy runtime
  halt, so it was **not** adopted. The cap remains 16.

## Correction

CSRF protection was not disabled or weakened. The server now accepts the
per-session CSRF token from either:

1. the `X-CSRF-Token` header (existing behavior), or
2. a `csrf` string field in the JSON body when the header is unavailable.

Both paths are checked against the stored session CSRF token with
`sec/ct-eq`. Missing or wrong tokens still return 403.

The browser sends `csrf` in the message JSON and logout JSON bodies, while still
sending the header. This works within the existing 16-header bridge limit. No C
runtime, S1, memory profile or database schema change is required.

## Tests

Run on an alternate port against temporary data because the live service owns
8443:

| Test | Result |
|---|---|
| `make w5.1-test` equivalent on port 8543 | **W5.1_PILOT PASS** |
| W5/W4/W3/W2/W1/W0 | **PASS** |
| G3G/G3H/JSON-J2-G3H | **PASS** |
| `make test` | **exit 0** |
| `make profile-check` | **PASS (8 profiles)** |
| `./check-frozen-s1.sh` | **PASS** at `f90496c…` |

The W5.1 test now includes a browser-like 20+ header request with CSRF in the
body and no CSRF header, expecting 201, plus the same request without a token
expecting 403.

## Required deployment changes (NOT APPLIED)

No Caddy or database change is required. Replace the app source and browser
asset, then restart the service:

```sh
# Stage the corrected files for root to install (developer)
install -d /tmp/glon-worlds-csrf-fix/web
install -m 0644 examples/glon-worlds-g3b/server.glon \
  /tmp/glon-worlds-csrf-fix/server.glon
install -m 0644 examples/glon-worlds-g3b/web/index.html \
  /tmp/glon-worlds-csrf-fix/web/index.html
```

Root terminal (after approval):

```sh
set -euo pipefail
TS=$(date +%Y%m%d%H%M%S)
cp -a /opt/glon-worlds/examples/glon-worlds-g3b/server.glon \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon.pre-csrf-$TS
cp -a /var/lib/glon-worlds/web/index.html \
  /var/lib/glon-worlds/web/index.html.pre-csrf-$TS
install -m 0644 /tmp/glon-worlds-csrf-fix/server.glon \
  /opt/glon-worlds/examples/glon-worlds-g3b/server.glon
install -m 0644 -o glon-worlds -g glon-worlds \
  /tmp/glon-worlds-csrf-fix/web/index.html \
  /var/lib/glon-worlds/web/index.html
systemctl restart glon-worlds
systemctl status glon-worlds --no-pager
curl -fsS https://worlds.tungjung.nz/ | grep -q 'csrf' && echo asset-ok
```

Rollback is to restore the two `.pre-csrf-$TS` files and restart the service.
Users, passwords, invitations, sessions and message history are untouched.

## Production-data note

During investigation, the live service was already listening on 8443 while
temporary tests assumed the port was free. This created test users
`csrfdebug` and `csrfcase` and posted test messages into the live database
before the mistake was detected. No production users, passwords, invitations or
messages were deleted. The test records should be reviewed and, if desired,
removed only with explicit approval and a database backup. Future local tests
must use a non-live port or stop the service intentionally.
