# HTTPS worker stall (GL-OPS-1): root cause and proposal

**Status:** PROPOSAL, awaiting the owner's approval. It changes the
architecture decision **"[DECISION] One worker, no concurrent evaluator
entry"** (`GLON-ARCHITECTURE-MEMORY.md`, HTTPS G1) and the G1 rule
"`num_threads` must not be raised without an explicit evaluator-ownership
design" (`docs/design/GLON-HTTPS-SERVER-G1.md`). This document is that
design. Nothing here is merged or deployed.

**Date:** 2026-12-05. **Branch:** `fix/https-worker-stall`, from
`design/gpk-2-build-config` at 949eb274. Frozen S1 is unchanged
(f90496c2).

## 1. Report

GL-OPS-1 (Glon Languages, native `glon` behind Caddy on 127.0.0.1:8443,
`--http-keep-alive`, static files served by CivetWeb through the L4A patch):
12 students requesting 4 assets each gave 48/48 HTTP 200, p50 2.1 s, p95
71.0 s, max 71.1 s and a total of 76.4 s. Intermittent hangs cleared when the
service restarted.

## 2. Root cause (reproduced, independent of the application)

CivetWeb ran with **one worker thread** (`num_threads=1`). A CivetWeb worker
owns a connection from accept to close. For each connection it does the TLS
handshake, waits for the request, serves it, and waits for further keep-alive
requests.

A connection that is opened but **sends no request** therefore holds the
only worker for the whole request timeout. Both the TLS handshake
(`sslize`) and the first request read are bounded by `request_timeout_ms`,
which is 10 s in Glon. Every other connection, including those whose
requests have already arrived, waits in CivetWeb's queue behind it.

Such connections are normal in front of a reverse proxy:
- spare upstream connections that a Go `http.Transport` dials (Caddy is
  built on it) and then parks unused in its idle pool when another
  connection frees up first;
- connections that browsers open speculatively.

The stalls add up in multiples of the timeout. A restart drops the parked
connections, which is why it cleared the hangs.

**Reproduction.** Loopback, self-signed certificate, a minimal app (`/status`
plus four static files: 5, 28, 12 and 98 KB). The runtime is the production
one: g3a 492f55f6 plus the L4A patch, built with `MODULES=http` and run with
`--http-keep-alive --http-root`. The load is 12 Python clients, each making
4 keep-alive GETs.

| Silent connections opened first | p95 | max | codes |
|---|---:|---:|---|
| none | 1.48 s | 1.79 s | 48 × 200 |
| 1 TLS (handshake done, no request) | 11.32 s | 11.67 s | 48 × 200 |
| 3 TLS | 31.30 s | 31.62 s | 48 × 200 |
| 2 TCP (no ClientHello) | 21.40 s | 21.72 s | 48 × 200 |
| **7 TLS** | **71.29 s** | **71.60 s** | **48 × 200** (the GL-OPS-1 figures) |
| 1 slow reader (4 KiB per 200 ms) | 1.85 s | 2.20 s | 48 × 200 |

Over loopback, a slow reader alone did not stall the others, because the
socket buffers absorbed these assets. The current development branch (no
static serving; dynamic `/status`) behaves the same: 2 silent connections
gave p95 21.46 s.

**Mitigation without code change** (production binary, 7 silent
connections): `--http-timeout-ms 2000` gives p95 15.2 s and `1000` gives
8.3 s. The stall shrinks with the timeout but does not go away. The timeout
also bounds slow legitimate clients.

## 3. Proposal: several I/O workers, one evaluator owner at a time

- **I/O workers:** CivetWeb runs `--http-threads N` workers, default 16 and
  at most 64.
  - The TLS handshake, request reads, CivetWeb static files and response
    writes proceed in parallel.
  - `--http-threads 1` restores the previous serial server exactly.
- **Evaluator ownership (the design G1 asked for):** the Glon session is
  entered only under the server mutex `http.lock`, as before. Under that
  lock run:
  - dispatch, building the request and calling the handler;
  - `http/take-response`, which copies the response into a self-contained
    C `http_response`;
  - the host pump (the file module's queue; before, it ran outside the
    lock, which was safe only with one worker);
  - every shared counter (`rejected` is now taken under the lock).

  So handlers still never run concurrently, and request ids, stale-handle
  checks and the single active request are unchanged.
- **The write happens outside the lock:** the response copy is written to
  the socket after the lock is released, so a slow reader cannot hold up
  evaluation for others. `completed` and the stop flag (`http/stop`,
  `--http-max-requests`) are set only after the write, so shutdown still
  happens after the last response is sent.
- **Thread affinity:** the evaluator has no thread-local or stack-base
  state. A search of `r0_s1*`, `s1.*` and the host files for `__thread`,
  `pthread_self`, stack-base and frame-address uses found none. It already
  ran on a CivetWeb thread, not the main thread.
- **CivetWeb flag:** `-DREENTRANT_TIME` on POSIX builds. CivetWeb otherwise
  formats `Date:` headers with `gmtime()`'s shared buffer; ThreadSanitizer
  reported this race. Windows' CRT keeps that buffer per thread, and
  MinGW lacks a plain `gmtime_r`.
- **Unchanged:**
  - the vendored CivetWeb source;
  - frozen S1, the language semantics and the Glon `http/` interface;
  - the defaults for keep-alive (off) and request timeout (10 s);
  - non-`http` builds, which are byte-identical (checked at -O2 for
    `:constrained` and `file,loop:general`).

**Residual limit:** silent connections beyond the worker count still wait
for a timeout. 20 silent connections against 16 workers gave max 9.85 s.
`--http-threads` and `--http-timeout-ms` let an operator size this.

## 4. Verification (Linux/WSL2, GCC 11.4, OpenSSL 3.0.2, loopback)

| Check | Result |
|---|---|
| Production configuration (L4A static patch on the fix), 7 silent TLS connections | p95 **0.18 s**, max 0.19 s, 48 × 200; the same binary with `--http-threads 1`: p95 71.34 s |
| Dynamic only, 7 silent TLS / 7 silent TCP | p95 0.22 s / 0.22 s |
| No silent connections | p95 0.06 s (was 1.48 to 1.65 s: handshakes now run in parallel) |
| `make https-stall-test` (new) | 4/4: control with one worker shows the stall (4.68 s at a 3 s timeout); 7 TLS + 7 TCP silent: max 0.93 s; 64 concurrent `/count` returned 1..64 exactly once (evaluation serialised); report requests = completed, errors 0 |
| ThreadSanitizer (Glon code instrumented; CivetWeb not), 5 × 128 requests from 32 clients with 3 silent connections | after `REENTRANT_TIME`: no reports, 640/640 completed |
| `make https-g1-test`, `https-g2-test`, `https-g3-test`, `https-g3a-test` | all PASS (G1 also runs `MODULES=file,http`) |
| Frozen S1 | unchanged |

**Not yet verified:**
- Windows and macOS, on the native matrix;
- Caddy itself (no Caddy or Go toolchain here). Caddy's Go transport
  behaviour is inferred, not observed;
- the GL-OPS-1 classroom load against a deployed build.

## 5. Integration notes

- `tests/config/net_test.sh` step 1 compares `file,http` builds with commit
  3b1f29b9. This change alters `http` builds on purpose, so that comparison
  must move its base to this change when the change is accepted. The other
  two combinations are unaffected.
- **Production** runs g3a 492f55f6 plus the L4A patch, not this branch.
  Deploying needs a decision: port this change to that pinned runtime, or
  move production to the fixed runtime plus the static-serving patch. Then
  validate behind Caddy before any deployment.
