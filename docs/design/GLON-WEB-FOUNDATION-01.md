# GLON-WEB-FOUNDATION-01 — secure web application foundation: inventory and design

Date: 2026-12-11. Branch: `web-foundation/01` (from `acct-r/runtime` 5344ec27).
Status: **WF-1 design and inventory only.** No runtime, library or test code yet.
Inputs: `GLON-HTTPS-INFRASTRUCTURE-AUDIT-01.md` (5344ec27); Glon Worlds W5.10
(`92d37ec6`); OpenViking `glon/worlds/reusable-abstractions.md`,
`glon/worlds/callback-activation-lifetime.md`, `glon/engineering-memory/https-*.md`.

Constraints carried into every increment: frozen S1 unchanged; constrained
memory profiles still build and pass; the single serialized evaluator is kept;
new Glon facilities are opt-in modules; the live Languages classroom is not
touched (DeepSeek is remediating pilot-07).

---

## 1. Inventory of reusable Worlds W5.10 code

Source: `examples/glon-worlds-g3b/server.glon` (3,319 lines; the auth layer is
lines 414–1345, about 930 lines / 44 KB), `glon_http.c` (1,570 lines),
`deploy/glon-worlds/pwa/sw.js`, `Caddyfile.worlds`.

| Facility | Worlds location | What it does | Reuse verdict |
|---|---|---|---|
| Peer address | `glon_http.c` (`ri->remote_addr` → 7th dispatch field), `modules/http.glon` `http/peer` | Transport peer passed to Glon | **Port** to canonical host; extend with an explicit trusted-proxy policy |
| Trusted client address | `gw/auth-loopback?`, `gw/auth-client-key` (476–490) | Honour `X-Glon-Client-IP` only from a loopback peer; Caddy overwrites the header with its observed address | **Generalise**: `--http-trusted-proxy` list instead of hard-coded loopback |
| Local bootstrap | `gw/auth-local-bootstrap?` (491–497) | First admin only from loopback with no proxy headers | App policy; document as a pattern |
| Session cookie | `gw/auth-cookie-token`, `gw/auth-cookie-clear` (499–510) | Fixed-length token from `Cookie`; clear cookie on logout | **Extract** to `session/`; parse cookie list properly (Worlds assumes the cookie is first) |
| Session lookup | `gw/auth-check`, `-check-sid`, `-check-token`, one-entry cache (517–746) | SHA-256 token hash → session row → user row; revoked/expired refused | **Extract** to `session/` (drop the app-specific action codes) |
| CSRF | `gw/auth-request-csrf`, `gw/auth-require-csrf` (545–613) | Per-session token from `X-CSRF-Token` or JSON body `csrf`; `sec/ct-eq` | **Extract** to `csrf/` as is |
| Logout | `gw/auth-logout-session` (588–623) | CSRF-checked revoke + cookie clear | **Extract** to `session/` |
| Registration | `gw/auth-register*`, `gw/auth-tx-*` (747–942) | Validated username, scrypt verifier, transactional insert, invitations | **Extract** core (`account/create`) ; invitations stay app policy |
| Login | `gw/auth-login*` (943–1094, 1314–1335) | Rate check → user row → scrypt verify (`ct-eq`) → session create → cookie + CSRF | **Extract** to `account/verify` + `session/create` |
| Timing equaliser | `gw/auth-dummy-deny` (1342–) | scrypt on a dummy salt for unknown users | **Extract** into `account/verify` |
| Login rate limit | `gw/auth-rate-check`, `-rate-fail`, `-rate-clear` (990–1008, 1259–1313) | SQLite `auth_rate(key,failures,expires_at)`; 5 failures / 300 s per client key and per username | **Extract** to `rate/` with parameters |
| Roles | `gw/admin?` (1447) | Role column in `users` | App policy; `account/` stores a role string |
| Service worker | `pwa/sw.js` (106 lines) | Allowlist of static paths; never `/api/`, `/media/`, non-GET, cross-origin; private-cache clear message on logout | **Basis** for the reference worker; add `no-store`/`private`/`Set-Cookie` response checks |
| Edge headers | `Caddyfile.worlds` | `nosniff`, `no-store` on app; overwrites forwarded headers | Move the defaults into the host (Caddy optional) |

Not reused: invitations, groups, private messages, media, previews (app
features); `glon_media.c` and `glon_preview.c` (separate host modules, outside
this brief).

Known hazard (OpenViking `callback-activation-lifetime.md`): a helper that
starts an async chain and returns before its callbacks run once caused a
data-stack halt in Worlds; standalone reproductions worked. Library words in
this design are themselves such helpers (`sqlite.glon` already is one, and
works). Mitigation: every library word is tested nested three deep, under
forced GC, and from inside a bridged HTTP handler, before any app adopts it.

---

## 2. Design

### 2.1 Host: cross-origin gate (default on)

Where: `glon_http.c`, at request start, before static serving, body read and
evaluation. No heap use; header comparisons only.

Applies to every method except `GET`, `HEAD`, `OPTIONS`.

| Request carries | Decision |
|---|---|
| `Sec-Fetch-Site: same-origin` or `none` | pass |
| `Sec-Fetch-Site: cross-site` | **403** |
| `Sec-Fetch-Site: same-site` | **403** by default (`--http-allow-same-site` to permit) |
| no `Sec-Fetch-Site`, `Origin` equal to an allowed origin | pass |
| no `Sec-Fetch-Site`, `Origin` present and different, or `null` | **403** |
| neither header (curl, scripts, server-to-server, old browsers) | pass — authentication and CSRF still apply |

Allowed origins: each `--http-origin https://host[:port]` (repeatable); when
none is given, `https://` + the request `Host` header (browsers send the true
host; a non-browser client that forges `Host` gains nothing because it is not
carrying a victim's ambient credentials). Opt-out: `--http-allow-cross-origin`.
Refusals return a fixed 403 text body with `no-store`, increment a counter
and appear in the access log.

The gate complements, and never replaces, authentication, authorisation and
CSRF tokens: requests without browser headers pass by design.

### 2.2 Host: default security headers

Added to every Glon and static response unless the application sets the same
header in its `respond-with` list (the app value then wins):

- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: same-origin`
- `X-Frame-Options: DENY`
- `Cache-Control: no-store` on Glon responses (existing behaviour, now
  documented as a contract; app may set a different value).

`Strict-Transport-Security` only with `--http-hsts SECONDS`, because the host
does not own the domain when a proxy terminates TLS. No CSP by default (app
specific); the secure example sets one.

### 2.3 Host: `http/peer` and trusted proxies

- Request block gains a 7th field `peer` (transport address), as in Worlds.
  Existing accessors are unchanged; `http/peer request` returns it.
- `--http-trusted-proxy ADDR` (repeatable; default none). New word
  `http/client-addr request`: the right-most `X-Forwarded-For` entry (or
  `X-Glon-Client-IP`) **only when** `peer` is a trusted proxy; otherwise
  `peer`. Forwarded headers from untrusted peers are ignored.
- Both bridges (source and native) carry the field; the R2 bridge tests are
  extended.

### 2.4 Glon: `sqlite/run` (extends `modules/sqlite.glon`)

```
sqlite/run  db sql params max-rows on-rows on-error   ; rows: block of row blocks
sqlite/one  db sql params on-row on-error              ; row or none
sqlite/do   db sql params on-done on-error             ; no rows; changes count
```

`params` is a block; each value binds by type (integer → `bind-int`, string →
`bind-text`, none → `bind-null`, binary → `bind-blob`). The statement is
finalized on every path, including bind and step errors (the SRS5 statement
leak). `max-rows` bounds memory. One prepared statement outstanding, as today.

### 2.5 Glon: `csrf/`, `session/`, `account/`, `rate/` (new opt-in modules)

```
csrf/token-of   request                       ; X-CSRF-Token, else JSON body "csrf"
csrf/check      request expected on-ok on-fail          ; sec/ct-eq

session/schema                                 ; CREATE TABLE IF NOT EXISTS ...
session/create  db user-id ttl on-made on-error ; -> [cookie-header csrf]
session/lookup  db request on-found on-none on-error    ; hashed token, not revoked, not expired
session/revoke  db request on-done on-error             ; + clearing cookie header
session/cookie  name token max-age                       ; HttpOnly; Secure; SameSite=Lax; Path=/

account/schema
account/create  db username display password on-made on-error  ; scrypt verifier
account/verify  db username password on-ok on-fail on-error    ; dummy scrypt for unknown users
account/set-password  db username password on-done on-error    ; revokes sessions
account/set-status    db username status on-done on-error      ; active | disabled

rate/schema
rate/check  db keys limit on-allowed on-limited on-error
rate/fail   db keys window on-done on-error
rate/clear  db keys on-done on-error
```

Configuration words (`session/cookie-name`, `session/ttl`, `rate/limit`,
`rate/window`, `account/scrypt-n`) are ordinary Glon values an app can
reassign. All SQL inside the modules uses `sqlite/run`/`one`/`do`. Usernames are
validated (`[a-z0-9._-]`, 3–32) before reaching SQL.

GPK-2: one option `web-auth` (requires `http`, `sec`, `sqlite`, `loop`) that
loads `csrf`, `session`, `account`, `rate` on demand, like `sec`. Constrained
profiles may select it; sizes are recorded by the configurator.

### 2.6 Reference service worker

`web/glon-sw.js` (browser component, documented with the HTTPS page), from the
Worlds worker:

- only same-origin `GET`; never `/api/` (configurable prefixes) or the worker
  itself; navigation network-first;
- caches only an explicit allowlist or versioned (`?v=`) paths;
- never stores a response with `Cache-Control: no-store` or `private`, a
  `Set-Cookie` header, `Vary: Cookie`/`Authorization`, or a non-`basic` type;
- versioned cache name, old caches deleted on activate; a `clear-private`
  message for logout.

### 2.7 Checks and gates

- **SQL construction lint** (`scripts/check-sql-construction.sh`, CI step):
  flags a string literal containing SQL keywords joined with `s/+` to a
  non-literal, in `apps/`, `examples/`, `modules/`, `demo/`. Integer joins are
  allowed only with a `;; sql-ok: <reason>` comment on the line. Test fixtures
  prove it catches the pilot-06 B2 shape and passes Worlds' integer joins.
- **Release source gate** (`scripts/release-source-gate.sh MANIFEST COMMIT`):
  the manifest lists deployed executable files (`.glon`, `.js`, `.html`,
  `glon` binary build inputs) with their deployed path and SHA-256; the gate
  fails unless each hash equals a blob at `COMMIT` (`git ls-tree`/`cat-file`).
  For the binary it checks the recorded source commit instead. Proposed as an
  addition to the Languages release policy (gate G15), adopted by DeepSeek
  after pilot-07.

### 2.8 Example and documentation

- `examples/https-auth/`: a small authenticated notes app using every
  facility (login, rate limit, session, CSRF, roles, `sqlite/run`, reference
  worker, CSP). It doubles as the integration test target.
- HTTPS page (`demo/shop/https.html`) and `config/help`: a table of what the
  host does automatically and what an app must still do.

---

## 3. Tests (independent security regression suite)

New `tests/web-foundation/`, run in CI by `make web-foundation-test`:

| Area | Cases |
|---|---|
| Origin gate | curl POST without headers → passes; forged `Origin` → 403; `Origin: null` → 403; `Sec-Fetch-Site: cross-site` with a matching forged `Origin` → 403; `same-site` → 403 / pass with flag; same-origin POST → passes; cross-site GET → passes; static files unaffected; opt-out flag; header case and duplicate headers; behind a proxy that preserves `Host` |
| Headers | defaults present on Glon, static, 403, 404, 500 responses; app override wins; HSTS only with flag |
| Peer / proxy | `X-Forwarded-For` ignored from untrusted peer; honoured from trusted; multi-hop takes right-most; IPv6 and mapped IPv4 |
| sqlite/run | every type binds; injection strings stored literally; `max-rows`; statement count after 1,000 bind/step errors unchanged |
| csrf/session/account/rate | token compare via `ct-eq`; missing/forged/other-session token; expiry; revocation on logout and password change; unknown-user timing equaliser; 5-failure limit per key and per username; forged forwarding headers do not evade limits |
| Async helper hazard | each library word nested three deep, under forced GC, inside bridged handlers |
| Service worker | headless Chromium against the example: after sign-in/out, Cache Storage holds no `/api/` or `no-store` entries; signed-in state survives reload |
| Lint and gate | fixtures pass/fail as specified |

Existing suites (`https-g1…g3a`, `https-bridge`, `https-static`, `https-stall`,
`acct-r4`, `sqlite-g3d`, `security-g3c`) must stay green; http parity baselines
move in a separate tests-only commit, as for R2/R3.

## 4. Measurements (recorded per increment)

- `glon` binary size per profile (`constrained`, `server`) and per module set;
  `.text` delta of the gate and headers.
- Load-cell / code-space cost of each new module (configurator records).
- RSS at idle and after 10,000 requests.
- Request latency p50/p95 with and without the gate (bridge benchmark), and
  `sqlite/run` versus hand-written prepare/bind chains.

## 5. Increments

| Step | Content | Exit criterion |
|---|---|---|
| WF-1 | this document | reviewed |
| WF-2 | host: origin gate, default headers, `http/peer`, trusted proxies, tests, measurements | all suites green; gate and header tests pass |
| WF-3 | `sqlite/run`/`one`/`do`; SQL lint in CI | lint catches the B2 fixture; existing SQLite suites green |
| WF-4 | `csrf/`, `session/`, `account/`, `rate/` from Worlds; GPK-2 `web-auth` option | library tests incl. async hazard pass |
| WF-5 | reference service worker + contract test | Chromium contract test passes |
| WF-6 | release source gate, secure example, documentation | example passes the full suite; gate fixtures pass |

Each increment: one or more commits on `web-foundation/01`, pushed to
`design/gpk-2-web-foundation` for the GPK-2 runner; results recorded in Git
and OpenViking.

## 6. Decisions requested before WF-2

1. The origin gate is **on by default for every HTTP build**. Known users
   (Worlds, Languages, examples) send same-origin requests only. Confirm.
2. `Sec-Fetch-Site: same-site` refused by default. Confirm.
3. CI branch name `design/gpk-2-web-foundation`. Confirm.
4. Base: this branch starts from `acct-r/runtime` (5344ec27), not from the
   unmerged SQLite-reply-containment integration (df12b5f7). The containment
   fix stays separate unless you want it as the base.
