# GLON-HTTPS-INFRASTRUCTURE-AUDIT-01 — web security responsibilities of the Glon HTTPS stack

Date: 2026-12-11. Author: Claude (independent audit). Status: findings and
recommendations only; nothing implemented.

Trigger: the pilot-06 post-deployment acceptance
(`tests/independent/glon-languages-acceptance/reports/GL-LANGUAGES-PILOT06-FINAL-ACCEPTANCE.md`,
commit 75a881b4) found three blockers in Glon Languages:

- **P06-B1** the browser service worker cached `/api/session` and `/api/sync`;
- **P06-B2** `/api/teacher/manage` built SQL by string concatenation;
- **P06-B3** teacher routes accepted cross-site requests (CSRF).

Sources examined: the G1–G3A and worker-stall design documents; `glon_http.c`,
`modules/http.glon`, `web.glon`, `sec.glon`, `sqlite.glon` at 75a881b4; the
canonical accounts app (`apps/glon-languages-accounts/app.glon`, 7979586a);
the deployed classroom app (`app9457.glon`, sha256 32b3dff9…, VPS only); Glon
Worlds W5.10 (`92d37ec6`: `examples/glon-worlds-g3b/server.glon`,
`deploy/glon-worlds/pwa/sw.js`, `glon_http.c`); the Shop HTTPS examples;
the Glon Languages repository history of `web/sw.js`; the release policy
(`glon-languages-policy` 52466041); OpenViking engineering memory
(`glon/engineering-memory/https-g3*.md`, `c3-server-stack-feasibility.md`,
`glon/worlds/reusable-abstractions.md`, `glon-languages/gl-l5.2-access.md`).

Labels: **[IMPL]** implemented and tested; **[DOC]** documented intention only;
**[ABSENT]** neither.

---

## 1. Summary

1. The HTTPS host (`glon_http.c`) does what its design documents promise. Every
   design document from G1 to G3A puts authentication, sessions, CSRF and
   public-internet hardening explicitly **out of scope**. The `sec` option says
   so in plain words: "These are primitives, not an authentication system:
   password storage, sessions and CSRF protection are written in Glon on top of
   them" (`config/help/option-sec.txt`).
2. The reusable layer that was meant to sit on top (auth, sessions, CSRF, rate
   limits) was identified as a high-priority extraction in the Worlds
   reusable-abstractions register (2026-11-28) but **never extracted**. Worlds
   implemented it correctly inside its app; Glon Languages re-implemented part
   of it independently and missed the rest.
3. Of the three defects, **none is a defect in the Glon host or libraries**, but
   each is a gap that the infrastructure leaves entirely to the application:
   - B1 (service worker): browser code outside Glon. The host already marks
     every dynamic response `Cache-Control: no-store`; the app's service worker
     ignored it. Worlds' worker excludes `/api/` and has a test.
   - B2 (SQL): the facility exists (`sqlite/bind-*`) and the rest of the same
     app uses it. The manage route did not. Nothing detects the omission.
   - B3 (CSRF): no facility exists. Worlds wrote its own; Languages protected
     student routes with its own token, but its teacher routes rely on a proxy
     header and have no CSRF defence at all.
4. The infrastructure has not diverged in code from its intent; it has diverged
   in **use**: a server designed as "loopback, trusted application, no
   public-internet hardening" now carries a public classroom with accounts, and
   the hardening milestone that would have made that safe by default was never
   scheduled.
5. A governance gap made B2 possible: the deployed accounts app (with the
   manage route) **is not in any Git repository**. It exists only as
   `/var/tmp/glon-card-accounts-stage/app9457.glon` on the VPS. The release
   policy records its hash but does not require its source to be committed.
6. CI covers transport, limits, TLS, static serving, bridging and the
   primitives well. It has **no test** for cross-site requests, response
   security headers, service-worker caching of API responses, or SQL built by
   concatenation in application code.

---

## 2. Existing reusable security facilities

| Facility | Where | Status |
|---|---|---|
| TLS only, no plaintext fallback; startup fails on bad TLS config | `glon_http.c`; G1 §8 | [IMPL] tested (`https-g1-test`) |
| Bounded request line, path, query, headers (32), body (`--http-max-body`, up to 64 KiB) | `glon_http.c`; R2 | [IMPL] tested (`https-bridge-test`) |
| Host-managed response headers: `Content-Type`, `Content-Length`, `Connection`, `Transfer-Encoding` filtered from the app; `Cache-Control: no-store` added to every Glon response | `glon_http.c:510–530` | [IMPL] tested (bridge, static) |
| Response-header injection guard on redirects | `glon_http.c:905` | [IMPL] |
| Static serving: off by default, regular files only, no listing, traversal/symlink escape refused, dot files refused, GET/HEAD only | `glon_http.c:800–912` (R3) | [IMPL] tested (`https-static-test`, 36 checks) |
| Request isolation: a failing SQLite/sec callback answers its own request with 500, the server keeps serving | R2, GL-RUNTIME-REQUEST-ISOLATION | [IMPL] tested (bridge §12) |
| Random bytes, SHA-256, scrypt, constant-time compare, clock | `glon_sec.c`, `modules/sec.glon` | [IMPL] tested (`security-g3c`) |
| Parameterised SQL (`sqlite/prepare`, `bind-int/text/null/blob`) | `modules/sqlite.glon:122–143` | [IMPL] tested, incl. "binding does not execute injected SQL" (`tests/sqlite-g3d/sqlite_tests.c:150`) |
| Form decoding with malformed-escape rejection; HTML escaping | `modules/web.glon` | [IMPL] tested |
| Bounded JSON decode/encode | `modules/json.glon` | [IMPL] tested |
| Path confinement for file and SQLite paths (`--io-root`) | `glon_io_file.c` | [IMPL] tested |
| Client peer address (`http/peer`) for trusted-proxy decisions | Worlds `glon_http.c` only | **[ABSENT] in canonical host** |
| SSRF-safe outbound fetch, bounded media upload | Worlds `glon_preview.c`, `glon_media.c` | **[ABSENT] in canonical host** |
| Sessions, cookies with safe flags, CSRF tokens, login rate limits, role checks | Worlds `server.glon` (app code); Languages `app.glon` (app code) | **[DOC] candidate library** (`reusable-abstractions.md` §4–5), never extracted |
| Cross-origin request policy (Origin / Sec-Fetch-Site) | — | **[ABSENT]** everywhere |
| Default security response headers (`X-Content-Type-Options`, `Referrer-Policy`, frame policy, HSTS) | Caddy in Worlds deployments only | **[ABSENT]** in host and in the Languages edge |
| Reference service worker that never caches API or `no-store` responses | Worlds `pwa/sw.js:68–80` (app code) | app-specific; no shared template or test |

---

## 3. Did Languages fail to use a facility, or was it never built?

| Defect | Facility existed? | What happened | Evidence |
|---|---|---|---|
| **B1** API responses cached by the service worker | The host sends `Cache-Control: no-store` on every API response. No shared service-worker template exists. Worlds has a correct worker (`/api/`, non-GET, cross-origin never cached) and a cache test. | Languages' worker caches every non-HTML GET cache-first and ignores `no-store`. It originally skipped requests carrying `Authorization`; GL-L5.2 (`135c9917`, 2026-12-03) removed that guard on the stated assumption that "learner data lives in localStorage and is never fetched over the network". Cloud accounts were later added on the same origin without the assumption being revisited. | `glon-languages` `web/sw.js` history; `gl-l5.2-access.md`; live `sw.js` af7d81d1… |
| **B2** SQL concatenation | **Yes.** `sqlite/bind-*`, used by every other query in the same app (the canonical 7979586a app has no concatenated SQL). The deployed app even defines a hex-literal helper `app/sql-text-expr`. | The manage route (reset/disable/enable and session revoke) concatenates `username`, `salt` and `hash`. The route was added after 7979586a and never committed, so it was never reviewed or tested. | `app9457.glon` `app/teacher-manage`, `app/teacher-manage-run`; `git log -S` finds no commit in either repository |
| **B3** CSRF on teacher routes | **No shared facility.** Student routes use an app-written per-session CSRF token. Teacher identity is a proxy-set header (`X-Glon-Teacher`, Caddy Basic auth), which has no session and therefore no token. | Cross-site POSTs carrying the browser's cached Basic credentials are accepted. Nothing in the host or libraries checks `Origin`/`Sec-Fetch-Site`. | `app/teacher-ok?` (header only); live probe in the pilot-06 report |

Smaller deviations found while comparing with Worlds:

- Languages compares the CSRF token with `str-eq`, not `sec/ct-eq` (Worlds uses
  `sec/ct-eq`, `server.glon:568`). Low risk at the pilot's request rates, but the
  library pattern exists.
- Languages relies on a proxy header for teacher identity; Worlds keeps roles in
  its own session table. Proxy-delegated authentication is legitimate, but it
  needs a cross-origin rule that the proxy (Caddy) does not supply by default.

---

## 4. Worlds and Shop

### Glon Worlds (W5.10, `92d37ec6`)

| Concern | Finding |
|---|---|
| SQL | 61 prepared/exec statements. User input always bound; the only concatenations insert integers (`s/from-int`) or constant SQL fragments (`server.glon:1795–1801`, `1570–1576`). **No equivalent of B2.** |
| CSRF | Per-session token on every state-changing route, accepted from `X-CSRF-Token` or a JSON body field, compared with `sec/ct-eq` (`server.glon:545–613`). Cookies `HttpOnly; Secure; SameSite=Lax`. **No equivalent of B3** for cookie-authenticated routes. No `Origin` check (defence in depth absent, not a defect). |
| Admin | Role from the session table, not a proxy header (`gw/admin?`). |
| Service worker | Excludes `/api/`, `/media/`, non-GET and cross-origin; tested (`tests/glon-worlds-w5.7/cache.py`). **No equivalent of B1.** |
| Trusted proxy | `X-Forwarded-For` honoured only from a loopback peer (`gw/auth-loopback?`, `http/peer`). The canonical host lacks `http/peer`, so this pattern cannot be ported as is. |

Worlds is the reference implementation of the missing library layer, but it
lives only in Worlds' application file.

### Glon Shop

- The Shop application runs entirely in the browser (WASM); it has no server
  and no server-side exposure.
- The Shop HTTPS teaching examples (`demo/shop/https-examples/`, the G3/G3A
  membership server) have **no authentication by design**, escape HTML/JSON
  output and parse forms strictly. Their membership POST accepts
  `application/x-www-form-urlencoded`, i.e. a simple cross-site form can
  trigger it. Harmless for a loopback teaching demo, but anyone who copies the
  example into a deployed service with ambient credentials inherits B3. The
  page says to put Caddy in front for a public site but does not mention CSRF.

---

## 5. What should be enforced by default

Principle: defaults belong where the decision is the same for every Glon web
application and the cost is a few lines of C or Glon; application-specific
policy stays in Glon modules that applications opt into, as `sec` and
`sqlite` already are.

### Host defaults (`glon_http.c`; small, no new dependencies)

1. **Cross-origin gate for state-changing requests, on by default.** For any
   method other than GET/HEAD/OPTIONS: if `Sec-Fetch-Site` is `cross-site`, or
   an `Origin` header is present and does not match the request's own origin
   (or a configured `--http-origin`), answer 403 before Glon runs. Requests
   without these headers (curl, server-to-server) pass unchanged. Opt-out flag
   for the rare application that is a deliberate cross-origin API. This one
   rule would have stopped B3 for every route of every app, including
   proxy-authenticated ones. Estimated 30–50 lines and one test file.
2. **Default safe response headers**, overridable by the app:
   `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`,
   `X-Frame-Options: DENY` (or `frame-ancestors 'none'`). HSTS stays an edge
   (Caddy) or flag decision, since the host does not own the domain.
3. **Keep `Cache-Control: no-store` on dynamic responses** (already done) and
   document it as a contract browser code may rely on.
4. **Port `http/peer`** from Worlds so trusted-proxy and rate-limit decisions
   can be made from the real peer, not client-supplied headers.

### Library layer (Glon modules, opt-in via GPK-2 like `sec`/`sqlite`)

5. **`sqlite/run`-style helpers** that prepare, bind a block of values, step,
   collect and finalize in one call, so the safe path is shorter than string
   concatenation. No new C.
6. **`csrf/` and `session/` vocabulary** extracted from Worlds (token issue,
   `sec/ct-eq` check, cookie serialisation with `HttpOnly; Secure;
   SameSite=Lax; Path=/` defaults, hashed session tokens, expiry, revocation),
   as the register proposed. Storage injected (a sqlite handle), so the
   footprint is paid only by apps that select it.
7. **A reference service worker** (browser component, documented with the
   HTTPS server) that never intercepts `/api/`, non-GET, cross-origin or
   `no-store` responses, with the Worlds cache test adapted as its contract
   test.

### Process

8. **Deployed application source must be in Git.** Extend the release policy:
   the app file's hash must equal a committed file at the release commit
   (gate failure otherwise). This is the control that would have put the
   manage route in front of a reviewer.

All of the above preserve composability (host rules are generic, library
modules are opt-in), small footprint (no new dependency; the host rules are
header comparisons), and constrained deployment (no new state, no memory
growth; the gate rejects before evaluation).

---

## 6. Divergence from architectural intent

| Intent (documented) | Current state | Divergence |
|---|---|---|
| Small embeddable HTTPS server; the application is trusted code (G1 §8 "Trust") | Unchanged | None in code |
| Auth, sessions, CSRF, public-internet hardening out of scope (G1 §8, G2 §7, G3A §11) | Still out of scope in the host and libraries | **Use has outgrown scope**: a public classroom with accounts runs on it |
| Loopback binding behind a TLS reverse proxy (G2 §7, Worlds register §1 "a policy, not a code guarantee") | Followed (Caddy in front) | The proxy is trusted to supply identity (`X-Glon-Teacher`) but not configured to supply cross-origin protection |
| Reusable auth/CSRF extracted "after the post-pilot audit" (Worlds register) | Never extracted; Languages re-implemented a subset | **Intended layer missing** |
| Single serialized evaluator, bounded caps, no-store dynamic responses | Unchanged; R2/R3 and isolation fixes kept these | None |
| Release from reviewed, version-controlled source (release policy §4) | Runtime reproducible from Git; the accounts app is not | **Process gap** |
| Canonical host = W5.10 capabilities consolidated (C3 plan) | `http/peer`, media and SSRF-safe fetch not ported | Partial consolidation (documented as staged) |

Documentation drift (minor): G2 §2 says `Cache-Control` set by the app is
filtered; the host now always adds `no-store` and passes an app-supplied
`Cache-Control` through as a second header (`glon_http.c:510–530`). Behaviour
is safe; the document should be corrected.

---

## 7. Test adequacy

| Responsibility | Covered by CI? | Gap |
|---|---|---|
| TLS, limits, header window, body caps, static safety, bridge isolation, graceful shutdown | Yes (`https-g1…g3a`, `https-bridge`, `https-static`, `https-stall`) | — |
| sec primitives, SQLite binding, path confinement | Yes (`security-g3c`, `sqlite-g3d`, `io-file`) | — |
| `Cache-Control: no-store` on dynamic responses | Yes (bridge, static tests) | — |
| Cross-site state-changing requests refused | **No** | host test once rule 1 exists; app-level test in `acct-r4` |
| Default security headers | **No** | host test |
| SQL built from strings in application code | **No** | a lint step over `apps/**/*.glon` and `examples/**/*.glon` flagging `s/+` joined to SQL keywords (allow-list for integer joins) |
| CSRF/session behaviour | App-level only (`acct-r4` student routes; Worlds pilots) | library tests once extracted; teacher routes untested |
| Service worker never caches API responses | Worlds only (`w5.7/cache.py`) | contract test for the reference worker; Languages has none |
| Deployed app = committed source | **No** | release gate |
| Independent acceptance suite (`tests/independent/`) | Not in CI by design | — |

---

## 8. Recommendations, in order

1. **Now, for the pilot (application fixes, already reported):** B1 worker
   excludes `/api/` and honours `no-store`; B2 manage route binds parameters;
   B3 refuse cross-origin teacher POSTs (Caddy matcher as the immediate
   measure). Commit the deployed accounts app to Git before redeploying.
2. **Host hardening milestone (small):** cross-origin gate (rule 1), default
   security headers (rule 2), `http/peer` port (rule 4), with tests.
3. **Library extraction:** `csrf/`, `session/` and `sqlite/run` from the
   Worlds implementation (register §4–5), with tests; migrate Languages'
   student and teacher routes onto it.
4. **Reference service worker** plus contract test, documented on the HTTPS
   page.
5. **CI additions:** SQL-concatenation lint; cross-origin and header tests;
   release gate tying the deployed app hash to a commit.
6. **Documentation:** state on the HTTPS page and in `config/help` which
   protections are automatic and which an application must add; correct the
   G2 `Cache-Control` note.

None of these changes the frozen S1 core, the memory profiles or the
serialized-evaluator model.
