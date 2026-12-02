# K2 Worlds compatibility inventory and integration sequence

Date: 2026-12-02  
Base: `development/glon-worlds-base` at `4364e1dd`  
Reference W5.7 K3: `glon-worlds-w5.7.3-hotfix` at `ac56bfa0` (hotfix.2)  
Production baseline referenced, never touched: W5.7.3-hotfix.1, binary
`bb2c249a`.

This is the Phase 1 inventory. It does not merge K3 into K2 and does not
change the W5.7 application.

## 1. Verified K2 environment

| Check | Result |
|---|---|
| `build-base.sh` (`task,loop`) | PASS; frozen S1 OK |
| `verify-base.sh ./glon` | PASS (`modules=task,loop`, server-https) |
| `build-base.sh file,http,task,loop` | PASS; OpenSSL 3.5.9 linked |
| `verify-base.sh ./glon` | PASS (`modules=file,http,task,loop`) |
| Final development binary | `7689294ef5d04b54d078d7093099d03dca5fcaded1fa6c4705381da9e835c278` |
| `.glon-config` | `modules=file,http,task,loop profile=server-https` |

The base has `VOCAB-1`, task-safe `loop`, corrected task GC, asynchronous
file I/O, synchronous HTTPS, native host values and JSON/web libraries. It does
**not** have the W5.7 host services.

## 2. First concrete K3-on-K2 failure

Probe command used K2’s `file,http,task,loop` binary, K2 `modules/web.glon`
and `modules/json.glon`, K3 `modules/sec.glon` and `modules/sqlite.glon`, and
the W5.7 server. The application loaded (no parse or VOCAB-1 failure) and
exited without a listener.

The first blocked operation is `gw/preflight`:

```glon
sqlite/open "users.db"
    func [db] [ ... gw/open-users ... ]
    func [e] [ ... ]
```

K2 has no SQLite host, so `sqlite/open` only queues a request. The callback
never runs, `gw/http.listen` is never reached, and no server starts. The same
applies to `sec/random`, `sec/sha256` and `sec/scrypt` used by
registration/login.

This means the first blocker is **host integration and pumping**, not parsing
or application syntax.

## 3. Capability inventory

| Capability | K3 implementation | K2 status | Interface / dependency | K3 tests | Order |
|---|---|---|---|---|---|
| Core evaluator, VOCAB-1, task, loop | common runtime | present | K2 base | `verify-base`, `task-iter-test`, `vocab1` | 0 |
| Synchronous HTTPS | `glon_http.c/h`, `http.glon` | present | `--host-bridge native`; 6-field request | `https-g1/g2/g3` | 0 |
| Task-mode HTTP / response ownership | K3 `glon_http.c` H2B/H3E, `--http-tasks/--http-threads/--http-bridge`; `http/task-mode`, `http/task-run`, `http/close-request`, `http/responses` | absent | K3 task mode, 7-field request incl. `peer`; task slots | `h3c-test`, `h3e-test`, `https-g3*` | 4 |
| Pre-response async pump (`sec`/`sqlite`) | K3 `glon.c` `drain_sec`, `drain_sqlite`, `pump_pre`; `glon_http.h` `pre_pump` | absent | host queues + callbacks; runs while request active | `h3e-test`, W5.7 startup | 3 |
| Security (`sec`) | `glon_sec.c/h`; `modules/sec.glon`; K3 `MODULES=sec` | absent | CSPRNG, SHA-256, scrypt, ct-eq, time; OpenSSL 3 | `make sec-test`; W5.7 auth | 2 |
| SQLite persistence | `glon_sqlite.c/h`; `modules/sqlite.glon`; K3 `MODULES=sqlite` | absent | open/prepare/bind/step/finalize/exec; 8-byte handles; path confinement; JSON1/RETURNING/upsert SQL | `make sqlite-test`; `tests/glon-worlds-w5.7/schema.py`, `storage.py` | 1 |
| Media upload/download | `glon_media.c/h`; `X-Glon-Media*` in `glon_http.c`; `/api/images/upload/` | absent | CivetWeb streaming; `--media-quota`; media root | `tests/glon-worlds-w5.4/media.py`; W5.7 image routes | 5 |
| Link preview | `glon_preview.c/h`; `X-Glon-Preview` | absent | libcurl; SSRF/redirect controls; media store | W5.7 `ra1` preview cases; G3A HTTPS | 5 |
| Fetch | K2 `modules/fetch.glon` only; no host | not built | host/curl service; W5.7 Worlds does **not** call `fetch/` | desktop fetch tests, not Worlds | defer |
| File I/O | K2 `glon_io_file*`, `file.glon` | present | async `io/*` queue; post-response pump | `io-file-*` | 0 |
| HTTP peer address | K3 `http/peer` and 7-field dispatch | absent (K2 6 fields) | add peer to dispatch and request block | W5.7 rate-key/auth tests | 3 |
| W5.7 auth/session/CSRF application | K3 `server.glon` | source present, host-blocked | reuses `sec`, `sqlite`, HTTP peer, messages | `registration_groups.py`, `invitations.py`, `ui.py` | after 1–4 |
| PWA/static shell | K3 `deploy/glon-worlds/pwa` | source present | file/HTTP serve; unchanged assets | `glon-worlds-w5.6-pwa/pwa.py` | after 3 |
| Data/schema | K3 `users.db`, `messages` table, `scripts/w5.7*.py` | unchanged files | schema `w5.7a`, messages `w5.7e`; no migration in phase 2 | `schema.py`, `storage.py` | after 1 |

## 4. Specific incompatibilities that must be addressed

1. **No SQLite/sec host queues in K2.** K2 has only file and synchronous HTTP
   host support. Port the K3 host services, not the application.
2. **No pre-response pump.** K2’s HTTP worker only pumps file I/O after
   dispatch. W5.7 startup/login queue SQLite/sec requests before a response;
   without a `pre_pump`, the handler returns without a response.
3. **No task-mode HTTP.** K3’s H2B/H3E implementation is needed for concurrent
   requests and W5.7 production parity. A single-request synchronous pump is
   enough for the first local milestone.
4. **HTTP request shape differs.** K3 passes seven fields including `peer`;
   K2 passes six. W5.7 `gw/auth-client-key` calls `http/peer`.
5. **Recursive Glon helpers exceed K2 task depth.** K2 documents about 27
   task-recursion levels. K3 modules and app contain:
   - `sec/hex-loop` (64 bytes for a SHA-256 hex value);
   - `sqlite/find`, `sqlite/remove` (queue depth up to 16);
   - app walks such as `gw/groups-loop`, `gw/members-loop`,
     `gw/excerpt-lead` and message scanning.
   Re-express those with K2 `loop/repeat`/`loop/while` or a bounded
   constant-depth iterator. Do not raise stack limits.
6. **VOCAB-1 binding audit.** The probe loaded the W5.7 source with no parse or
   binding error, but the K3 sources predate VOCAB-1. Audit assignments to
   globals defined in another source; use the existing pre-bind blocks or
   `set 'name value`. This is a semantic audit, not a wholesale rewrite.
7. **Host bridge.** Use `--host-bridge native` for SQLite/sec and HTTP.
   The K2 source bridge has the known 511-byte failure.
8. **Capacities.** K2 server-https has 1,531 S1 cells free after
   file/http/task/json/web/loop. K3 sec/sqlite are mostly native C, but their
   Glon modules add code. Measure with `MODULES=file,http,sqlite,sec,task`
   before adding media/preview. Keep `loop` and `task` independently
   selectable.
9. **Media/preview are not needed to serve a text message** but are required
   for existing image/preview routes and data. Defer them behind the basic
   server.

## 5. Smallest viable integration sequence

The first milestone is a **single-request synchronous development server**,
not production task-mode concurrency.

### M0 — branch and inventory

This branch; no runtime changes in this step.

### M1 — SQLite host and vocabulary

Port `glon_sqlite.c/h` and `modules/sqlite.glon` from K3 with:
- K2 Makefile `MODULES=sqlite`, pinned SQLite headers;
- K2 host-value/native replies and `sqlite/take-request` driver;
- `sqlite/find`/`remove` rewritten with `loop` or bounded iteration;
- K3 `sqlite-test` plus `tests/glon-worlds-w5.7/schema.py` and `storage.py`
  against disposable databases.

Exit criterion: a K2 program can open `users.db`, run schema DDL, prepare a
bound insert and read a row.

### M2 — security host and vocabulary

Port `glon_sec.c/h` and `modules/sec.glon` with:
- K2 Makefile `MODULES=sec`, OpenSSL 3;
- CSPRNG/SHA-256/scrypt/ct-eq/time host calls;
- `sec/hex` and constant-depth helpers rewritten with `loop`;
- `sec-test` and W5.7 authentication tests.

Exit criterion: registration/login primitives work on K2 with no recursion
guard.

### M3 — pre-response pump, peer and a working app

Add K3’s `pre_pump` hook to K2 `glon_http.c/h`, wire `drain_sec`/`drain_sqlite`
in K2 `glon.c`, and add the seventh `peer` field to HTTP dispatch and the K2
HTTP vocabulary.

Run the W5.7 app with one HTTP worker and `--host-bridge native`, using a
disposable copy of a W5.7 fixture database:

- serve `/`;
- register/login a test account;
- post and read a basic message;
- preserve IDs, URLs, schema and session/CSRF semantics.

No task-mode HTTP yet. This is the smallest working Worlds development server.

### M4 — task-mode HTTP

Port K3 H2B/H3E task-mode HTTP and CLI options (`--http-tasks`,
`--http-threads`, `--http-bridge`), response ownership, open-id bookkeeping and
`http/task-mode`/`http/task-run`/`http/close-request`.

Run `h3c-test`, `h3e-test` and the W5.7 concurrent login/refresh tests. Keep
the synchronous pre-pump path available as the single-thread fallback.

### M5 — media and preview

Port `glon_media.c/h` and `glon_preview.c/h`, the `X-Glon-Media*` and
`X-Glon-Preview` hooks, `--media-quota`, and the media/preview routes. Run
`tests/glon-worlds-w5.4/media.py` and the W5.7 preview/image cases.

### M6 — VOCAB-1 and depth audit

Audit all K3 application/module globals and recursive walks. Replace remaining
unbounded recursion with `loop` where K2’s task depth requires it. Run the
W5.7 registration, groups, invitations, admin, PWA and UI suites on disposable
data, plus the K2 task/loop suites.

### M7 — qualification

Only after M0–M6: profile/capacity check, Linux endurance, then defer the
five-platform matrix and any production migration to a separate approved
phase.

## 6. Decisions

- Do not copy K3 `glon.c` or `glon_http.c` wholesale.
- Reuse K3 host implementations as isolated capabilities and adapt their
  build/pump interfaces.
- Use the synchronous pre-pump for the first milestone; add H2B/H3E for
  concurrency rather than blocking the first server on it.
- Preserve W5.7 schema, IDs, URLs, session cookies and CSRF behavior.
- Use disposable data; no production database migration.
- Do not change frozen S1, production, or existing `glon-worlds-*` worktrees.
- Use `--host-bridge native` for HTTP/SQLite/sec.

## 7. OpenViking

The `openviking` tool namespace is not available in this session, so this
inventory is recorded in the repository here. No OpenViking write was made.

## 8. Immediate next action

Implement M1 only: port and test the SQLite host/vocabulary on this branch,
with no W5.7 application or production change. Stop for review after the M1
test result and capacity measurement.
