# GLON-WEB-FOUNDATION-01 — secure web application foundation: inventory and design

Date: 2026-12-11. Branch: `web-foundation/01` (from `acct-r/runtime` 5344ec27).
Status: WF-1 design (approved); WF-2 host policy, WF-3 parameterised SQLite,
WF-4 web-auth libraries and WF-5 reference service worker implemented
(§7–§10); WF-6 to come.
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
loads `csrf`, `session`, `account`, `rate` on demand, like `sec`. Sizes are
recorded by the configurator (as built, the set does not fit the 64K
constrained profile; see §9).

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

As built (§10): `web/glon-sw/glon-sw.js` with a per-app manifest; there is no
`clear-private` message, because nothing private is ever stored.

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

## 6. Decisions (approved 2026-12-11) and resulting design changes

1. Cross-origin protection is **on by default in every HTTP build**.
2. Same-site but cross-origin state-changing requests are **refused by
   default**; explicit, narrow exceptions only.
3. CI branch: `design/gpk-2-web-foundation`.
4. Base stays `acct-r/runtime`; the SQLite-reply containment (df12b5f7) is not
   incorporated until its open runtime issues are independently resolved;
   integration testing later.

Additional requirements and how the design meets them:

| Requirement | Design |
|---|---|
| Validate the complete public origin (scheme, host, port) | `--http-origin https://host[:port]` compared exactly after normalisation (lower-case scheme and host, default port 443 removed). Without it, `https://` + `Host`. |
| No global disabling; narrow exceptions | **No global opt-out flag.** Exceptions: `--http-trusted-origin ORIGIN` (another origin allowed to send state-changing requests, e.g. a same-site sibling) and `--http-cross-origin-path PREFIX` (paths that accept any origin, e.g. a webhook). Both repeatable, both logged at startup. |
| Forwarded headers only from trusted proxies | `--http-trusted-proxy ADDR` (repeatable, default none). From any other peer the host **removes** `Forwarded`, `X-Forwarded-*`, `X-Real-IP` and every `X-Glon-*` header before Glon sees the request, so an app cannot trust them by accident. Deployments that pass identity headers from a local proxy must name it (`--http-trusted-proxy 127.0.0.1`). |
| Transport peer distinct from resolved client | Request fields `peer` (socket address, `http/peer`) and `client` (`http/client-addr`: right-most `X-Forwarded-For` entry from a trusted proxy, else the peer). |
| Missing browser headers are not authentication | Gate passes header-less requests, documented as "not an exemption"; the auth modules require session + CSRF regardless; tests send header-less forged requests at protected routes. |
| GET/HEAD/OPTIONS never change state | Documented rule; the example app and the auth modules only change state on POST/PUT/PATCH/DELETE; the SQL lint flags `INSERT/UPDATE/DELETE` reached from a handler branch that tests only `"GET"` (best-effort, reviewed). |
| Applications cannot weaken defaults accidentally | App-supplied `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` are accepted only if at least as strict as the default (otherwise the default is sent and the event counted); every app `Set-Cookie` gets `Secure` and `SameSite=Lax` added when missing; `Strict-Transport-Security` from the app is ignored unless `--http-hsts` is set. |
| Service worker: explicit public-static allowlist; `Set-Cookie` not visible to fetch | The reference worker caches **only** listed public static paths (and `?v=`-versioned copies of them); response-header checks (`no-store`, `private`) are a second line only. A migration test installs an old unsafe worker with poisoned `/api/` entries, then the new worker, and asserts the poisoned caches are gone and sign-in works. |
| Secure sessions | `session/` issues `HttpOnly; Secure; SameSite=Lax; Path=/` cookies, stores only token hashes, enforces absolute expiry, rotates the token on login and privilege change, revokes on logout, password change and disable. |
| Shared-IP rate limiting | Per-username lockout (5 failures / 5 min) does not affect other users; the per-client-address limit is a much higher ceiling (default 50 / 5 min) and counts only failures for distinct usernames, so one classroom IP is not locked out by one student. |
| `sql-ok` exceptions justified and reviewed | `;; sql-ok: <reason>` with a non-empty reason; the lint lists every exception with its reason; `scripts/sql-ok-allowlist.txt` records reviewed exceptions by file and hash of the line, so a new or changed exception fails CI until reviewed. |
| Optional modules cost nothing when unused | `web-auth` modules load on demand like `sec`; the host gate, headers and peer fields are C and fixed-size (measured per profile). |
| Independent acceptance | On completion, acceptance is run by an agent other than the implementer (DeepSeek or a fresh session) against the committed suite and the design. |

## 7. WF-2 implementation evidence (host request policy)

Implemented as approved in §6: `glon_http.c`, `glon_http.h`, `glon.c` (flags
`--http-origin`, `--http-trusted-origin`, `--http-cross-origin-path`,
`--http-trusted-proxy`, `--http-hsts`; the three list flags take up to 8
entries each) and `modules/http.glon` (`http/dispatch` now takes `peer` and
`client`; accessors `http/peer`, `http/client-addr`).

- **Gate:** runs in `http_begin_request` before static files and before the
  request enters Glon. Order: safe method or excepted path passes; duplicate
  `Origin`/`Sec-Fetch-Site` refused; `Origin: null` or malformed refused; Origin
  must normalise to the public origin or a trusted origin;
  `Sec-Fetch-Site: same-site|cross-site` requires a trusted origin; other values
  refused; no browser headers passes. Refusals answer 403 with the default
  headers and are counted (`cross_origin_refused=` in `--http-report`).
- **Headers:** host-managed Cache-Control (one `no-store`; the app's value is
  dropped, removing the G2 duplicate), X-Content-Type-Options and
  Strict-Transport-Security; X-Frame-Options and Referrer-Policy keep only
  stricter app values. Set-Cookie gains `Secure` and `SameSite=Lax` when
  missing. Replaced app values are counted (`weakened=`). CivetWeb's own
  responses (static files, its errors) get the same headers through
  `additional_header` (and `strict_transport_security_max_age` with
  `--http-hsts`); the static 301 is written by Glon's host and carries them too.
- **Peer/client:** `peer` is the transport address (`::ffff:` mapping
  removed). From a trusted proxy, `client` is found by reading every
  `X-Forwarded-For` line (joined in order) right to left and skipping entries
  that are themselves trusted proxies; the first other entry is the client. A
  malformed entry stops the walk and the nearest trusted hop is used.
  `Forwarded` and `X-Real-IP` never set the client. From any other peer,
  `client` is the peer. (The right-to-left walk for proxy chains was added in
  the WF-2 follow-up after the owner asked for multi-proxy tests.)
  From untrusted peers `Forwarded`, `X-Forwarded-*`, `X-Real-IP` and `X-Glon-*`
  are removed before the header block is built (source and native bridges).
- **Compatibility:** the Glon Languages accounts app reads `X-Glon-Teacher`
  set by the local Caddy; its launch commands and `tests/acct-r4` now name
  `--http-trusted-proxy 127.0.0.1`. No other in-tree HTTP app reads forwarded
  headers. The live classroom and Worlds deployments are unchanged; they run
  older runtimes and must add the flag when they adopt this one.
- **Tests:** `tests/web-foundation/host_test.py` (`make web-foundation-test`,
  CI step `web-foundation`): 149 checks, including non-browser clients,
  missing, forged, null, duplicate and mismatched (scheme, host, port) origins,
  same-site refusal, both exception kinds and their boundaries, invalid
  configuration, headers on Glon/403/static/redirect responses, weakening
  attempts, cookie hardening, HSTS, untrusted and trusted proxies, malformed
  and IPv6 X-Forwarded-For; repeated with `--http-bridge`, `--host-bridge
  native` and both. Existing suites green: https-g1, g2, g3, g3a, static,
  bridge (stall 11+11), web-forms, host-values, acct-r4, config-costs,
  config-test, config-manifest. `config-acct-r1-test`: only the three HTTP
  builds differ from 0c7f0efe (expected; baselines move in a separate
  tests-only commit).
- **Measurements** (WSL2, `MODULES=http MEM_PROFILE=server`, base 6ad61d09):

  | | base | WF-2 | delta |
  |---|---|---|---|
  | `.text` -O0 | 286,487 | 296,655 | +10,168 B |
  | `.text` -O2 | 270,777 | 278,135 | +7,358 B |
  | `.data`+`.bss` | 14,445,640 | 14,448,792 | +3,152 B (policy tables) |
  | `http.glon` loader cells | 1,620 | 1,692 | +72 (+2 globals) |
  | server CPU per request, -O2, 16 clients, GET/POST mix with Origin, Sec-Fetch-Site and X-Forwarded-For | ~785 µs | ~880 µs | +~95 µs |
  | p50 / p95 latency, 16 clients | 44.2 / 49.1 ms | 44.3 / 49.5 ms | within noise |
  | throughput, 16 clients | 353 req/s | 351 req/s | within noise |
  | peak RSS | 25.9 MiB | 26.0 MiB | +0.1 MiB |

  Latency is dominated by an existing ~44 ms delayed-ACK interaction on
  keep-alive connections in both builds, so the per-request policy cost is
  measured as server CPU time instead.

### 7.1 WF-2 follow-up (owner requests of 2026-12-11)

- **Direct backend access:** with `--http-trusted-proxy 127.0.0.1` and the
  listener on every address, requests connecting from 127.0.0.2 and from the
  host's own network address had every forwarded and `X-Glon-*` header removed
  (including mixed-case and repeated lines) and could not choose their client
  address. The boundary is the transport peer, so a backend reachable directly
  is protected; deployments should still bind to loopback behind their proxy.
- **Conflicts and chains:** repeated `X-Forwarded-For` lines are joined in
  order; a conflicting `Forwarded` is ignored; with two trusted proxies the
  client is the right-most untrusted entry and client-written entries to its
  left are ignored; a long run of trusted entries cannot shift it; chains are
  bounded (the right-most 32 entries are read). With the default source
  bridge, headers over 511 bytes are refused with 431 (existing limit);
  `--host-bridge native` handles a 201-entry chain.
- **Path exceptions:** `/hook` covers `/hook` and `/hook/...` only — not
  `/hooks`, `/hook-admin`, `/hook.json`, `/HOOK`, `/api/hook` or dot-segment
  and percent-encoded escapes such as `/hook/..%2fapi`. An exception ending in
  `/` (`/in/`) does not cover `/in`. CivetWeb decodes and normalises the path
  before the gate (`//hook` and `/a/../hook` are the `/hook` route), and the
  test confirms Glon receives exactly the path the gate checked.
- **Tests:** `host_test.py` sections 6–8; 199/199.
- **Baselines:** `ACCT_R1_HTTP_BASE`/`HC2_HTTP_BASE` (functional, byte
  identity) follow the current HTTP runtime; `ACCT_R1_HTTP_REF` keeps 0c7f0efe,
  the last HTTP runtime before this work, as a fixed size reference reported in
  `config-acct-r1-test` section 5 (`.text` +6,096 bytes at -O2 in both
  `http,loop general` and `http server`, informational). The request benchmark
  in §7 was taken against 6ad61d09, whose runtime source is identical to
  0c7f0efe, so it is also the historical performance reference.
- **Not part of WF-2:** the ~44 ms keep-alive latency is recorded as a
  separate investigation (OpenViking
  `glon/engineering-memory/investigation-http-keepalive-44ms.md`).

## 8. WF-3 implementation evidence (parameterised SQLite and the SQL checker)

**API** (`modules/sqlite.glon`, loaded only when a program names `sqlite/`):

```
sqlite/run db sql params max-rows on-rows on-error   ; rows: cons list [row rest] | none
sqlite/one db sql params on-row on-error              ; first row or none
sqlite/do  db sql params on-done on-error             ; none; a row is an error
sqlite/each rows f                                    ; walk rows in order
```

`params` is a block (or `none`); integers bind as integers, strings as text,
`none` as NULL and `[ 'blob bytes ]` as a BLOB (the form a row uses); anything
else fails with `'sqlite 'bad-param`. The statement is finalized on every path
before `on-error` runs, and a finalize failure never replaces the original
error. Exactly one callback runs, once. All callbacks are literal closures, the
supported form for continuations that outlive their helper (laws §4; see
OpenViking `glon/worlds/callback-activation-lifetime`).

Compared with the hand-written chain in pilot-06 (prepare, bind each value,
step, finalize, an error callback at every level), a lookup is now one call:

```
sqlite/one db "SELECT id FROM students WHERE username=?" reduce [ username ]
    func [row] [ ... ] func [e] [ ... ]
```

**Departures from §2.4, and why:**

- Rows are a cons list `[row rest]`, not a block of rows. Glon has no word that
  builds a block of a length known only at run time; the cons list is the
  existing library convention (`json.glon`, `sqlite/remove`). `sqlite/each`
  walks it.
- `sqlite/do` answers `none`, not the number of changed rows. The host has no
  atomic "changes" operation, and a following `SELECT changes()` could
  interleave with other queued requests. `UPDATE … RETURNING` with
  `sqlite/run` is the atomic way to learn what changed; `sqlite/do` refuses a
  row (`'unexpected-row`) so the two are not confused.
- Floating-point parameters are not supported (Glon has no float values).

**Tests** (`make web-foundation-test`, CI step `web-foundation`):

- `tests/web-foundation/sqlite_run.glon` via `sqlite_test.py`, with the source
  and native bridges: types (NULL, BLOB with NUL and 0xFF), result order, empty
  results, the pilot-06 B2 injection shape and a `DROP TABLE` inside a value
  stored as data, nine error paths (prepare, three kinds of bad parameter, too
  many parameters, UNIQUE, row limit, bad `max-rows`, a row from `sqlite/do`)
  each calling `on-error` exactly once, three levels of nesting, 300 mixed
  operations and errors (more than the 32 statement slots), 10 concurrent
  calls. `--sqlite-report` shows `finalized_stmts=0` (no statement left open);
  the database is read back with Python's `sqlite3`. 25 Glon checks; 12 harness
  checks.
- Garbage collection: the same program in a build with the file module and
  `--gc-report`: 49 collections during the run, every check passes.
- Bridged HTTP handlers (`sqlite_http.glon`, `--http-bridge`): handlers return
  before the database answers and the callbacks respond; 32 clients × 25 rounds
  of insert, hit, miss, bad parameter and a bounded list; all 3,200+ responses
  correct, every insert stored, no statement left open, clean stop.
- Existing suites green: sqlite-acceptance, acct-r4, config-costs,
  config-test, config-manifest, config-acct-r1 (44/44; no C changed, binaries
  byte-identical). Frozen S1 unchanged.

**Measurements** (`make web-foundation-bench`; WSL2, `-O0` development build,
400 operations per variant, median of 5 runs, per operation):

| operation | direct chain | helper | overhead |
|---|---|---|---|
| insert (native bridge) | 7.30 ms | `sqlite/do` 7.95 ms | +0.65 ms (+8.9%) |
| lookup (native) | 2.83 ms | `sqlite/one` 3.18 ms | +0.35 ms (+12.5%) |
| 10-row read (native) | 9.73 ms | `sqlite/run` 11.17 ms | +1.44 ms (+14.8%) |
| insert (source bridge) | 7.30 ms | 8.23 ms | +12.7% |
| lookup (source) | 2.83 ms | 3.12 ms | +10.2% |
| 10-row read (source) | 9.88 ms | 11.03 ms | +11.6% |

Code space: the sqlite library grows from 1,507 to 3,069 loader cells (+11
globals, +27 code cells for the parameter type test). It is loaded only by
programs that name `sqlite/`.

**Observation, not addressed in WF-3:** every row is one host round trip
(about 0.7 ms at `-O0`), whether stepped by hand or by `sqlite/run`. An early
version of the HTTP test listed a table growing to 800 rows from 32 clients and
got correct 503 queue timeouts. Handlers should bound reads with `LIMIT` and
`max-rows`; a host operation that returns several rows per round trip would be
a separate runtime change.

**SQL construction checker** (`scripts/check-sql-construction.sh`, CI step
`sql-construction`; fixtures `tests/web-foundation/sql_lint_test.sh`, 11/11):
flags `s/+` joins where SQL text (or a variable built from SQL text) meets a
non-literal. An exception needs `;; sql-ok: <reason>` and an entry in
`scripts/sql-ok-allowlist.txt` (path, SHA-256 of the line, reviewer note); a
new, edited or removed exception fails until reviewed, and every exception is
listed with its reason. The repository currently has none. Run against the
Worlds W5.10 server (92d37ec6) it reports all six SQL joins there (lines 1797,
1799, 2940, 2972, 2977, 2993: integer ids and a constant column list, safe on
review but each would need a recorded exception) and passes line 1723's
literal-only join. The checker is a heuristic review aid: it supplements code
review and the injection regression tests and does not replace them.

### 8.1 Worlds W5.10 SQL warnings: review (WF-4 request)

The six joins the checker reports in `examples/glon-worlds-g3b/server.glon`
(92d37ec6) were reviewed by hand. None is exploitable; two are worth
parameterising when Worlds is next changed. The live Worlds deployment was not
modified.

| Line(s) | What is joined | Source of the value | Classification |
|---|---|---|---|
| 1797, 1799 | a world slug and a suid into an `INSERT` | built only with `s/from-int` from integer database ids | **safe**; remediation recommended as hygiene: bind them, so safety does not depend on how the slug is built |
| 2940, 2972, 2977, 2993 | `users-cols` into `SELECT` statements | a constant column-list literal (line 2937), assigned once, in the loopback-only G3H user registry | **safe**; no remediation needed (a recorded `sql-ok` exception if Worlds ever runs the checker) |

## 9. WF-4 implementation evidence (web-auth libraries)

Six Glon libraries under one GPK-2 option, `web-auth` (`MODULES=...,web-auth`;
requires `http`, `sec`, `sqlite`, `loop`). No C code beyond the loader: glon
loads each library only when a program names its words (`auth/`, `session/`,
`csrf/`, `account/`, `rate/`, `web-auth/`), after comments are stripped and
only at a word start, bringing `sec`, `sqlite` and `auth` first. A build
without the option compiles nothing new, so its binaries are byte-identical.

| Library | Provides | Ported from Worlds W5.10 / new |
|---|---|---|
| `auth` | ordered, bounded `sec` queue (`auth/sec`); `sha256`, tokens, `ct-eq`; cookie parsing; username and hex checks | sec chains, cookie parsing / **new** queue (Worlds answered 503 when `sec` was in use) |
| `session` | `web_sessions`: token stored as raw SHA-256 (BLOB), per-session CSRF token, absolute expiry, rotation at login, logout, per-user cap, `revoke-user` | `auth_sessions_v2` / **new** epoch binding, rotation, cap, BLOB hash |
| `csrf` | `X-CSRF-Token` header checked with `sec/ct-eq` | `gw/auth-request-csrf` (header form only) |
| `account` | `web_accounts`: scrypt (16384/8/1) verifier, dummy hashing for unknown and disabled users, `epoch`, set-password/status/revoke-all, bounded `list` | `users` + `user_passwords`, dummy scrypt / **new** single table, epoch, bounded listing |
| `rate` | per-username lock (5 failures / 300 s) and per-client limit on **distinct usernames** (50 / 300 s) | `auth_rate` / **new** distinct-username client limit |
| `web-auth` | `setup`, `login`, `require` (session + CSRF on every state-changing method), `logout`, `busy?` | composed from the above |

**Departures from §2.5** (all narrower or safer):
- `session/create` takes the request and the account epoch and rotates any
  presented session; its insert succeeds only if the account is still active at
  that epoch (one `INSERT ... SELECT ... WHERE EXISTS`), so a password change or
  disable racing a login cannot leave a live session.
- Revocation of all of a user's sessions is atomic: `set-password`,
  `set-status` and `revoke-all` bump the account's `epoch` in the same
  statement that changes it, and `session/lookup` joins on the epoch.
- `csrf/check` takes an error callback (the comparison is a `sec` operation),
  and accepts only the header, not a JSON body field.
- `rate/check|fail|clear` take a username and a client address, not a key
  list; the client limit counts distinct usernames, so one student's repeated
  mistakes count once against a shared classroom address, while a client
  trying many usernames is limited.
- Usernames are `[A-Za-z0-9._-]`, 3–32 bytes, unique without regard to case.
- The session cookie is `glon_session`; Worlds' one-entry token cache (which
  compared raw tokens with `str-eq`) was not ported.

**Finding: the host already serialises whole requests.** After dispatching a
request, glon drains its `sec` and SQLite chain to completion before taking the
next request, so concurrent logins never find `sec` busy and Worlds' 503
"authentication busy" path was unreachable from separate requests. The queue in
`auth/sec` still matters when one handler starts several `sec` operations at
once; it is tested directly (`auth_unit.glon`). The consequence for capacity is
that every request's CPU is serial: see the measurements.

**Tests** (`make web-foundation-test`, `tests/web-foundation/auth_test.py`,
95/95, plus 126 Glon checks in `auth_unit.glon` per bridge):
cookie attributes; only the token's digest stored; CSRF refused when missing,
wrong, malformed, from another session or from a header-less (non-browser)
client, on POST, PUT and DELETE, with nothing written; forged Origin refused by
the host gate first; GET needs no token; rotation; logout needs CSRF and clears
the cookie; expiry; password change, disable and revoke-all end every session,
re-enabling revives none; per-user cap; username, duplicate (case) and password
validation, 5,000-byte password and 3,000-byte username at login (invalid usernames reach the rate table only as one shared key); dummy hashing (wrong password 74 ms,
unknown user 73 ms, disabled 74 ms, scrypt N=16384, `-O0`); rate limits (one
student of 30 on one address locked alone, the other 29 unaffected, the lock
holds from every address, a client spraying 50 usernames limited, other clients
not); 32 simultaneous logins; 32 clients x 20 protected writes, each stored
under its own user; bounded listing (limits 0 and 101 refused); the `sec`
queue bound (two waiting operations finish in order, two beyond the bound are
refused at once); 40 nested rounds of every call on both bridges; the same
under garbage collection (19 collections); no statement left open at exit;
clean stop; equal heap high-water mark (34,720 cells) for a program that does
not name the libraries, with and without the option, and none loaded by words
in comments.

**Measurements** (server CPU per request from `/proc`, sequential HTTPS
requests, `make web-foundation-bench`):

| Request | `-O0` | `-O2` | over an unauthenticated read (`-O2`) |
|---|---|---|---|
| unauthenticated read (one `sqlite/one`) | 4.75 ms | 3.30 ms | — |
| authenticated read (`web-auth/require`) | 11.40 ms | 6.75 ms | +3.45 ms |
| CSRF-protected write (+ one `INSERT`) | 23.05 ms | 12.80 ms | +9.50 ms |
| login (scrypt N=16384, rate, session) | 96.75 ms | 66.75 ms | +63.45 ms |

Peak RSS 44 MiB in both. Two changes made during WF-4 after measuring: the
session token's digest is stored raw (hex encoding in Glon cost about 1.5 ms
per request) and cookies are scanned with `s/scan-set` over byte sets built on
first use (the byte loop cost about 2 ms); together they cut the authenticated
read from +13.1 ms to +3.45 ms at `-O2`. Because requests are serial, one login
holds the evaluator for about 67 ms at `-O2`: 30 students logging in at once
wait up to about 2 s.

Code space (loader cells, measured on every profile): auth 2,172 (+62 code),
session 3,244, csrf 223, account 3,117, rate 1,850, web-auth 814; 11,420 in
all, on top of `sec` (901) and `sqlite` (3,069). The whole set does not fit the
64K constrained profile, and the validator says so; it fits desktop-4m and
larger. Nothing is spent until a program names the libraries.

Not in WF-4 (per instruction): batched SQLite fetching (recorded as
`investigation-sqlite-row-roundtrip`), any live application upgrade.

## 10. WF-5 implementation evidence (reference service worker)

**What was built.**

- `web/glon-sw/glon-sw.js` (9,247 bytes; 3,582 gzipped), from the Worlds
  W5.10 worker. Applications serve it unchanged and describe themselves in
  `glon-sw-config.js`: `app`, `version`, `precache`, `assets`,
  `assetPrefixes`, `navigateFallback`, `networkOnly` (default `/api/`) and
  `purgeCaches`. Manifest entries that are not same-origin paths, overlap
  `networkOnly` or make `/` a prefix are dropped and reported as `problems`.
- Stores only listed same-origin `GET`s whose response is `200`, `basic`,
  without `no-store` or `private`, and not varying on `Cookie` or
  `Authorization`. Never intercepts non-GET, cross-origin, `networkOnly` or
  `Authorization` requests, so an API call made offline fails as a network
  error. An unlisted page offline gets an explicit offline page (`503`,
  `X-Glon-Offline: 1`). `Set-Cookie` is not visible to the worker, so the
  allowlist, not response headers, is what keeps personal data out (§6).
- Activation deletes the app's older caches and every `purgeCaches` prefix
  (the pilot workers' `glon-static-*`), claims open pages and posts
  `glon-sw-activated` with the purged names. `localStorage`, IndexedDB and
  cookies are not touched.
- `Range` requests (audio): a miss stores the whole file in the background;
  later ranges, also offline, are cut from it.
- `web/glon-sw/glon-sw-client.js`: `status()` (`offlineReady`, `missing`),
  `serverReachable()` (separate from `offlineReady`), and `queue(account)`,
  a per-account `localStorage` queue whose items are removed only after the
  server accepts them.
- Host: `--http-static-cache none|revalidate`. Default `none` keeps CivetWeb's
  `NO_CACHING` headers (`no-store`, `private`), so a correct worker stores
  nothing. `revalidate` sends `Cache-Control: no-cache` for `--http-root`
  files only, through a 7-line hook in the vendored CivetWeb
  (`mg_glon_static_revalidate`). Glon answers keep `no-store`. +448 bytes of
  `.text` at `-O2`.

**Defect found by the tests.** The first version did not read or cancel the
body of a response it decided not to store. Against a server without
`revalidate`, each such response held a browser connection, and installation
stalled once the per-host pool was used up. Unstored bodies are now
cancelled.

**Tests** (`make web-foundation-sw-test`, `tests/web-foundation/sw/`): a Glon
server with `web-auth` accounts and a personal `GET /api/progress`, behind a
test stand-in for Caddy on `http://localhost` (a secure context, so workers
run without certificate trust). The starting points are the real pilot-04 and
pilot-06 workers, copied byte for byte (`fixtures/`). 121 checks, passing on 3
consecutive runs:

| Case | Chromium | Pixel 7 / iPhone 13 (Chromium emulation) | Firefox |
|---|---|---|---|
| Negative control: the pilot worker serves alice's `/api/progress` to bob | pilot-04 and pilot-06 | pilot-06 | pilot-06 |
| Upgrade in the open tab, no reload: pilot cache purged, nothing personal stored, bob sees his own data, his 2 offline events survive and are delivered under bob only | yes | yes | yes |
| Two open tabs upgraded together, both controlled and live | yes | yes | — |
| Account switching: alice's 3 pending events are not sent under bob; sent when she returns | yes | — | — |
| Fresh browser: precache, `offlineReady`; offline lesson page, `/student/` fallback, 503 offline page for unlisted pages; offline API calls and login fail as network errors; `offlineReady` true while `serverReachable` false | yes | yes | API case only |
| Personal JSON on a listed path (answered by Glon with `no-store`), cross-origin and `POST`: none stored | yes | yes | yes |
| Audio `Range`: whole file stored after a miss; offline range 100–199 byte-identical | yes | yes | — |
| Server without `revalidate`: worker installs, stores nothing, reports all 6 precache entries `missing` | yes | — | — |

Firefox: Playwright's Firefox does not route new page loads through a service
worker (a page is controlled only after `clients.claim()`), so only cases on
already-open pages run there. WebKit could not be run locally (missing system
libraries); iPhone 13 is Chromium emulation of size and touch, not Safari.

**Measurements** (Chromium, 200 sequential fetches through the test proxy):

| Request | No worker: median / p95 | Worker: median / p95 |
|---|---|---|
| static `style.css` | 48.0 / 51.8 ms | 1.9 / 2.5 ms (from cache) |
| `/api/session` (pass-through) | 52.0 / 54.7 ms | 52.0 / 56.0 ms |

The 48–52 ms without the worker is mostly the known keep-alive delay
(`investigation-http-keepalive-44ms`).

**Regression.** `https-static-test`, `https-bridge-test`, `web-foundation-test`,
`acct-r4-test` and `web-forms-test` pass; frozen S1 is unchanged.
`config-acct-r1-test`: the three HTTP builds changed (`glon_http.c` and
CivetWeb), the other five are byte-identical; the baselines move in a separate,
tests-only commit.

**Migration guidance:** `web/glon-sw/README.md`. Live Languages and Worlds
deployments were not changed.

### 10.1 WF-5 follow-up (owner approval of 2026-12-11, with conditions)

The owner approved WF-5 and `--http-static-cache revalidate` (off by
default), on these conditions:

| Condition | How it is met |
|---|---|
| Only public, non-personal files cacheable; protected static files keep `no-store` | `revalidate` now applies only under `--http-static-public PREFIX` (up to 8, same boundary rule as `--http-cross-origin-path`; matched on CivetWeb's cleaned path). Other static files keep the `no-store, private` opt-out. `revalidate` without a prefix, or a prefix without `revalidate`, refuses to start. Tested directly, through `..` and encoded path tricks, and with a protected file listed in the manifest by mistake (served `no-store`, never stored). |
| Document HTTP-cache revalidation versus the worker's cache | `web/glon-sw/README.md` "Two different caches". Finding: under `NO_CACHING` CivetWeb never answers 304, so HTTP revalidation always re-downloads the file; the worker's cache is what gives speed and offline use. 304 support was left out. |
| Test version transitions with old pages | Case V (Chromium and Firefox): an open v1 page is told v2 activated, then gets v2 assets rather than stale v1; v1's cache is deleted; its API calls and queue still work; an asset dropped from v2 is fetched live. |
| One app's cleanup cannot delete another app's caches | `app` must match `[a-z0-9][a-z0-9-]{0,63}` (no `:`). `purgeCaches` entries under 4 characters, or able to match any `glon-sw:` cache, are refused and reported. Case I: `glon-sw:other:1`, `glon-sw:wf5test-old:3`, `glon-worlds-static-*` and `glon-swx` survive activation. A manifest named `wf5test:other` with `purgeCaches` `glon-`, `glon-sw:`, `g` and `glon-sw:other:` deletes nothing, stores nothing and reports 5 problems. |
| Caddy preserves the intended headers | `caddy_headers_test.py` (24 checks) with Caddy v2.11.9 (the VPS binary) configured like the Languages deployment (`reverse_proxy`, `encode gzip zstd`, `request_header -X-Glon-Teacher`, `basic_auth`). Public files keep exactly `no-cache` (with ETag and Last-Modified) for GET, HEAD, `Range` and gzip. Non-public, protected and Glon answers keep `no-store`. Caddy adds no `Expires`, `Age` or `max-age`. Seven path tricks against the protected route all get 401. CI installs Ubuntu's `caddy` package. |
| Offline needs a previously populated cache | README "Offline needs a populated cache". Case O: a first visit while offline fails. |
| Safari/WebKit outstanding | Recorded in the README and as an open engineering issue. Chromium iPhone emulation is not Safari acceptance. |

Cost after the follow-up: `.text` +1,412 bytes at `-O2` in `MODULES=http`
server relative to WF-4; worker 10,817 bytes (4,110 gzipped).
`make web-foundation-sw-test`: 24 Caddy checks and 170 browser checks, green
on 3 consecutive runs.
