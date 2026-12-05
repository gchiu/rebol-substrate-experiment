# HTTPS worker stall (GL-OPS-1): root cause, design and validation

**Status:**
- APPROVED, 2026-12-05. The owner replaced the G1 decision "One worker, no
  concurrent evaluator entry" with: *"Concurrent HTTPS transport workers are
  permitted. Entry into the Glon evaluator and access to shared mutable
  runtime state must remain serialised."*
- Implemented on two branches:
  - `fix/https-worker-stall`, based on `design/gpk-2-build-config` 949eb274;
  - its backport to the production runtime, `fix/https-worker-stall-g3a`,
    based on g3a 492f55f6.
- Linux validation is complete. Windows and macOS are pending on the native
  matrix.
- Not merged, not deployed. Production waits for the owner's review of the
  validation report. RC1 is kept separate from this work.

## 1. Report

GL-OPS-1: Glon Languages, a native `glon` behind Caddy on 127.0.0.1:8443,
run with `--http-keep-alive`. Static files are served by CivetWeb through
the L4A patch.
- 12 students each requested 4 assets: 48/48 HTTP 200, p50 2.1 s, p95
  71.0 s, max 71.1 s, total 76.4 s.
- Single requests sometimes ended as "HTTP 000/timeout".
- A restart cleared the stalls.

## 2. Root cause

CivetWeb ran **one worker** (`num_threads=1`). A worker owns a connection
from accept to close. It does the TLS handshake (`sslize`), reads the request
(the first request is bounded by `request_timeout_ms`, 10 s; keep-alive
requests by `keep_alive_timeout_ms`, 500 ms), runs the handler, and closes.

**What blocks the worker:**
- A connection that sends no request holds the only worker for the whole
  10 s.
- Every connection queued behind it waits, even when its request has
  already arrived.

**How Caddy feeds it:**
1. Caddy's Go transport opens a connection to the backend for almost every
   request. It can't reuse one, because the single worker is busy, partly
   with its own 500 ms keep-alive waits.
2. Connections it ends up not using are parked unused.
3. The backend's listen backlog fills (200), and new connections time out.
4. A restart empties the backlog.

**Reproduced on the production runtime** (g3a 492f55f6 + L4A, `MODULES=http`,
`--http-keep-alive --http-root`), on loopback:

| Scenario | Result |
|---|---|
| 12 clients × 4 GETs; 0 / 1 / 3 / 7 silent TLS connections opened first | p95 1.48 / 11.3 / 31.3 / **71.3 s**; all 200 (7 matches GL-OPS-1 exactly) |
| Behind Caddy 2.11.9, 8 rounds of GL-OPS-1's classroom load (real assets) | p95 2.5 s every round; the listen backlog grows 26 → 72 → … → **201** and stays full; a fresh connection then gets **HTTP 000 after 60 s** |

## 3. Design

- **Transport workers:** `glon --http-threads N`, default **32**, at most 64.
  `--http-threads 1` keeps the former serial server for constrained
  deployments.
- **One evaluator owner at a time.** The server mutex `http.lock` covers
  every entry into the Glon session:
  - dispatch and `http/take-response`;
  - `http/stopped?`;
  - the host pump (the file module's queue; before, it ran outside the
    lock, which was safe only with one worker);
  - every shared counter and flag. Workers update `rejected`, `completed`,
    `stop_requested`, `fatal` and `inflight` under the mutex, and the main
    loop reads them under it.
- **Response ownership.** `http_take_response` copies the status, content
  type, headers and body byte by byte out of the Glon heap. They go into an
  `http_response` on the worker's own stack: about 70 KB in a 138 KB frame
  (`-fstack-usage`).
  - After the mutex is released, nothing refers to the Glon heap; the copy
    lives until the callback returns.
  - The write happens outside the mutex, so a slow reader cannot hold up
    evaluation.
- **Shutdown and limits.**
  - Once `http/stop` has been seen, or a fatal error has occurred, further
    requests get **503 without entering Glon**.
  - `--http-max-requests N` caps completed plus in-flight requests, so
    exactly N are evaluated.
  - `completed` and `stop_requested` are set only after the response has
    been written, so the final response is sent before `mg_stop`.
- **CivetWeb build options** (its own; the vendored source is unchanged):
  - `-DREENTRANT_TIME` on POSIX: `gmtime_r`/`localtime_r` for Date headers;
  - `-DSTOP_FLAG_NEEDS_LOCK`: an atomic stop flag.
- **Unchanged:** frozen S1, the `http/` interface, the keep-alive default
  (off), the request timeout (10 s), and builds without `http`, which are
  byte-identical.

## 4. Choosing the default worker count

Only connections that send no request cost a worker 10 s. How many there are
depends on the proxy's dialling. The measurement was 10 back-to-back
browser-like rounds through Caddy (no connection cap), then fresh-connection
probes:

| Workers / timeout | Backlog after | Fresh connections |
|---|---:|---|
| 1 / 10 s (old) | 202 | 000 after 40 s (twice) |
| 16 / 10 s | 143 | 000 after 40 s (twice) |
| 16 / 2 s | 125 | 18.5 s, then 0.05 s |
| **32 / 10 s** (two runs) | **0** | **0.05 s** |
| 32 / 2 s | 0 | 0.05 s |
| 64 / 10 s | 0 | 0.05 s |
| 1 / 10 s + Caddy `max_conns_per_host 1` | 0 | 0.47 s, 0.05 s (rounds still serial: max 2.0 s) |
| 16 / 10 s + Caddy `max_conns_per_host 16` | 0 | 0.42 s, 0.05 s |

**Decision:**
- The default is **32**. The proposed 16 did not pass validation without a
  proxy-side cap.
- The request timeout stays at 10 s, so slow legitimate clients are
  unaffected.
- **Deployment guidance:** behind a reverse proxy, cap the proxy's backend
  connections to at most the worker count. In Caddy:
  `transport http { max_conns_per_host N }`. Then no spare connection can
  occupy a worker.

**Memory:**
- `--http-threads 1`: RSS 7.2 MB idle, 8.0 MB after 96 concurrent clients.
- 16: 7.5 / 11.9 MB.
- **32: 7.9 / 16.1 MB.**
- 64: 8.7 / 24.4 MB.
- Virtual size grows by about 74 MB per worker. That is 8 MB stack and
  malloc-arena reservations, not resident memory. On 64-bit Linux that is
  immaterial; constrained or 32-bit hosts should use a small
  `--http-threads`.

## 5. Validation (Linux/WSL2, GCC 11.4, OpenSSL 3.0.2, Caddy 2.11.9)

| Check | Result |
|---|---|
| **GL-OPS-1 classroom test**, corrected production runtime (g3a backport + L4A), behind Caddy, real Glon Languages assets (`/student/`, `curriculum.json`, bundle `colors-001.glon`, 178 KB WAV), 12 students × 4 browser-like parallel fetches | 8 rounds: p95 **0.10–0.13 s**, 48/48 200 each, backlog 0, fresh connection 0.045 s. 20 back-to-back rounds: worst request 0.15 s, backlog 0. (Old runtime: p95 2.5 s, backlog 201, fresh connection 000 after 60 s.) |
| `make https-stall-test` (12 checks with `--static`): silent-connection control and fix; serialised evaluation (64 concurrent counter requests give 1..64 once); isolation (256 mixed GET/POST echo requests each get their own method, query and body); 16 handler SIN!s under load (500, server keeps serving); 24 abrupt client disconnects; `http/stop` under 16-client load (exit 0, no 500; late requests 503); `--http-max-requests 20` with 48 concurrent requests (exactly 20 evaluated); SIGTERM under load (exit 0); static files under load with 7 silent connections (sha256 identical) | PASS on both branches |
| ThreadSanitizer, **CivetWeb instrumented** (CivetWeb, glon_http.c and the evaluator at -O1 with `-fsanitize=thread`), the full stall test | 0 reports. One suppression, in CivetWeb's `STOP_FLAG_ASSIGN`: a plain read feeding a compare-and-swap retry loop, benign. Before the fixes TSan found: the `gmtime` buffer (fixed by `REENTRANT_TIME`); main-loop reads of the counters without the lock (fixed); CivetWeb's plain stop flag (fixed by `STOP_FLAG_NEEDS_LOCK`) |
| `make https-g1-test` / `g2` / `g3` / `g3a` | PASS on both branches |
| Frozen S1 | unchanged |

**Pending:**
- **Windows and macOS:** `scripts/ci/native-suite.sh` gains the
  `https-stall` step on all five platforms. Windows stops the server through
  `--http-stop-event`.
- **Production deployment:** after the owner's review.

## 6. Production build (after review)

The production runtime is g3a 492f55f6 with
`glon-languages/bench/glon-l4a-static.patch`.
- With the backport, two hunks of that patch conflict with the new config
  field: the `root` field and its default. A rebased patch is produced from
  the backport, applied and tested.
- Run it with the same flags. Optionally set `--http-threads` and the Caddy
  `max_conns_per_host` cap.

## 7. Integration notes

- `tests/config/net_test.sh` step 1 compares `file,http` builds with
  3b1f29b9. This change alters `http` builds on purpose. The baseline is
  updated only after the intentional binary changes are reviewed
  (`glon_http.o`, `glon.o` and `civetweb.o` change; nothing else does).
