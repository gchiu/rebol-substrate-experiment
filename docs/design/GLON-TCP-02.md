# GLON-TCP-02 — asynchronous I/O composition

Status: **design recorded before host-dispatch changes.** TCP-01 commit
`07db434` is accepted as the initial transport, subject to regression and
independent verification. No Firebird protocol implementation.

Worktree: `/var/tmp/glon-tcp-01`, branch `tcp-01` (continued for TCP-02 until a
separate acceptance branch is cut).

## 1. Problem

The services were built independently:

- `http` is a CivetWeb server. With `--http-bridge`, one main thread dispatches
  a request, drains `sec`/`SQLite` (`pre_pump`) and `file` (`pump`), then takes
  `http/take-response`.
- `file`, `sec` and `SQLite` queue host requests; their callbacks run on the
  main thread.
- `net` (libcurl) has its own worker and refuses requests from an HTTP handler
  (`net/serving`) because its worker cannot re-enter the evaluator.
- `tcp` (TCP-01) is drained only between top-level sources; it is not in the
  HTTP bridge, and its DNS lookup is synchronous.

The composition target is one serialized evaluator with asynchronous services:
an HTTPS handler starts a TCP operation and returns; TCP completes; its callback
may start SQLite/file/sec work; the bridge drains all services; the callback
responds. No worker thread may enter Glon.

## 2. Invariants

1. **One evaluator.** Only the bridge/main thread calls `r0_s1_session_run_block`.
   Service workers may block, resolve DNS or wait on sockets; they never call
   Glon. They hand results to the main thread through queues/pipes.
2. **Request/reply correlation.** Every operation has an opaque id; a stale
   reply is a `SIN!`, not a response for another request.
3. **Bounded work.** Per-service queues, payload caps and deadlines; the HTTP
   bridge has a per-request drain deadline. No unbounded callback chain.
4. **No busy wait.** Socket readiness uses `poll`; DNS uses a result pipe; the
   bridge uses its condition variable/timed wait.
5. **No hidden blocking.** TCP host calls are non-blocking. DNS is moved to a
   resolver worker. File/SQLite/sec remain the existing asynchronous queues.
6. **Authority unchanged.** Loading a module grants no authority; TCP still
   requires `--allow-tcp`.

## 3. Service pump composition

The bridge's `http_drain_services()` currently calls `pre_pump` (sec/SQLite)
then `pump` (file) in a bounded loop. TCP is added as a third drain turn:

```
round:
  pre_pump   (sec/SQLite; may queue TCP/file/file)
  pump       (file; may queue TCP/sec/SQLite)
  tcp_pump   (TCP; may queue file/sec/SQLite/TCP)
until all three report no work, or the request deadline expires
```

`tcp_pump` is the existing `drain_tcp`: it takes all queued TCP requests,
submits them, polls busy connections, replies, and repeats. Callbacks may queue
more TCP, file, sec or SQLite work. The outer bridge loop runs again for any
new work.

`http.pump` becomes a wrapper when `tcp` is compiled:

```
pump_bridge(user):
  loop:
    file drain (if file)
    tcp drain (if tcp)
    if tcp made no progress: return 0
```

`pre_pump` remains sec/SQLite. A `tcp`-only server uses `pump_bridge` without a
file drain. This preserves the existing file/sec/SQLite behaviour.

`net` remains deliberately unavailable inside an HTTP handler for now. Its
libcurl worker is a separate service and `modules/net.glon` sets
`net/serving` at HTTP start. Allowing it would require its own bridge-safe
pump and a decision about its worker/HTTP interaction; this is recorded as a
follow-up, not silently changed.

## 4. HTTPS handler issuing TCP

Handler pattern (one request, no synchronous blocking):

```glon
handler: func [req] [
  tcp/open reduce [ 'host "127.0.0.1" 'port 9101 ]
    func [h] [
      tcp/write h "ping"
        func [n] [
          tcp/read h 64
            func [r] [
              http/respond req 200 "text/plain" block-at r 0
              tcp/close h func [z] [none] func [e] [none]
            ]
            func [e] [http/respond req 502 "text/plain" "tcp read failed"]
        ]
        func [e] [http/respond req 502 "text/plain" "tcp write failed"]
    ]
    func [e] [http/respond req 502 "text/plain" "tcp open failed"]
]
```

The handler returns; the bridge drains TCP; the callback is still inside the
current `http/dispatch` request, so `http/respond` is valid. If the handler
returns without a response and never queues work, the bridge's existing
"no response" path applies.

## 5. HTTP client disconnection

CivetWeb does not expose a public per-connection liveness check while a handler
is blocked. The bridge therefore guarantees:

- service waits are bounded by TCP/DNS deadlines and the bridge drain deadline;
- the response is written after the drain; a disconnected client makes
  `mg_write` fail and increments `write_failures` (not a server failure);
- a TCP callback after a timeout/disconnect still uses the request id; a stale
  response cannot address another connection (`http/respond` validates the
  current request);
- no worker thread holds the evaluator while a socket waits.

A deterministic test will abort an HTTPS request while the handler waits on a
slow TCP peer, then verify the server remains live and a subsequent request
succeeds. If a future CivetWeb API exposes liveness, the bridge can cancel the
TCP operation earlier; that is an optimization, not a correctness requirement.

## 6. Asynchronous DNS with deadlines

TCP-01 currently calls `getaddrinfo` in the drain path. Replace it with a
**resolver job**:

- `tcp/open` copies host/port, creates a pipe and starts a resolver thread;
  state `resolving`.
- The resolver thread calls `getaddrinfo` and, under a small mutex, stores the
  result and writes one byte to the pipe; it never touches Glon.
- The TCP service includes the pipe read end in its `poll` set. The connect
  deadline covers resolution plus connect.
- On deadline/cancel/close, the connection marks the job abandoned and closes
  the read end; the resolver thread frees its result when it returns. No
  unbounded join, no SIGPIPE (the write is guarded by the mutex/abandoned flag).
- Resolver threads are bounded by the connection table (64).
- A resolver failure is `SIN! 'tcp 'dns`; timeout is `'timeout`.

This keeps DNS off the evaluator thread and gives a bounded connect deadline.

## 7. Completion-queue memory

TCP-01 reserves 64 × ~65.6 KiB ≈ **4.2 MiB** in `glon_tcp_service` even when
idle. TCP-02 investigates:

- **Option A (chosen):** completion results own only read data. `step` allocates
  exactly `read_max` bytes for a completed read; `pop` transfers ownership;
  the CLI frees it after `tcp/reply`. Idle service cost drops to the slot table
  plus small queue entries; worst-case transient memory is still bounded by
  active reads.
- Option B: one completion per poll and a queue of four; lower memory but
  less batching.
- Option C: fixed 4 KiB read results; unacceptable for binary protocols.

Option A is implemented and measured. Other results (open/write/state/errors)
carry no data buffer.

## 8. Lifecycle, cancellation, GC

- Handles remain slot + generation; close invalidates the generation.
- `tcp/close` cancels a pending operation and closes; `tcp/cancel` completes the
  operation with `cancelled` and keeps the connection.
- A resolver/monitor thread must never retain a Glon value or pointer.
- The service destructor closes all descriptors and frees completion data.
- No finalizer is added; the contract remains explicit close. The GC test
  repeatedly opens/closes with one slot.

## 9. Cross-platform and CI

TCP-01/02 are POSIX (`poll`, `pthread`, `getaddrinfo`, non-blocking sockets) and
target Linux; macOS uses the same APIs. Windows needs a Winsock port
(`WSAPoll`/`select`, `closesocket`, thread/pipe equivalents). The optional
module is marked Linux/macOS for now; builds without `tcp` remain unchanged on
all platforms. CI matrix:

- Linux: minimal, file, loop, tcp, file+tcp, http+tcp, config-check, TCP tests,
  full regression.
- macOS: at least minimal/file/loop/tcp build + TCP tests once the runner is
  available.
- Windows: no-TCP builds unchanged; TCP explicitly excluded until a Winsock
  port is accepted.

## 10. Test plan

1. Live HTTPS handler opens a TCP connection to a separate loopback echo server
   and returns its bytes to the browser.
2. Multiple concurrent HTTPS clients, each with an independent TCP connection.
3. TCP callback initiates SQLite/file work; SQLite/file callback initiates TCP
   (cross-service chain).
4. Slow TCP peer + aborted HTTPS client: server remains live, later request
   succeeds, no stale response.
5. Asynchronous DNS: a delayed resolver (test hook or loopback name) expires at
   the connect deadline; numeric loopback still works; no evaluator block.
6. Cancellation/close while resolving/connecting/reading; handle reuse.
7. Repeated open/close and GC pressure.
8. Queue bounds: too many TCP requests/connections; no unbounded growth.
9. `make tcp-test`, `make test`, `config-test`, frozen S1, minimal build.
10. CONNECT_ONLY comparison: document libcurl's raw mode as an alternative, not
    used; it does not replace the native transport.

## 11. Decisions

| # | Decision |
|---|---|
| C1 | Keep the native TCP transport; do not replace it with libcurl |
| C2 | Bridge drains sec/SQLite, file and TCP in a bounded loop |
| C3 | TCP callbacks run only on the evaluator thread |
| C4 | Async DNS via a resolver thread + pipe, bounded by connect deadline |
| C5 | Dynamic completion data; remove the fixed ~4.2 MiB reservation |
| C6 | HTTP disconnect is tolerated via bounded waits and write-failure accounting; no stale response |
| C7 | `net` remains unavailable inside handlers; revisit separately |
| C8 | No Firebird protocol/auth/encryption in TCP-02 |
| C9 | Frozen S1 and optional module packaging preserved |
| C10 | Cross-platform: POSIX now; Winsock port is a separate acceptance item |

## 12. Implementation results

Implemented on branch `tcp-01` after `5689e1d`.

### 12.1 Service composition

`pump_async` (glon.c) alternates the file pump and `drain_tcp` until a TCP
drain reports no progress.  The HTTP listener calls it from
`http_drain_services()`; `pre_pump` still drains sec/SQLite around it.  A
TCP-only build (`http,tcp,loop`) uses the same function with no file drain.
`contain_callback_sin` is enabled for the TCP bridge, so an uncaught `SIN!`
in a TCP callback fails the request, not the process.

Only the bridge/main thread enters Glon.  Service workers still never call the
evaluator.  `net` (libcurl) remains unavailable inside handlers: its worker has
no bridge-safe pump and is a separate decision.

### 12.2 Asynchronous DNS

`glon_tcp.c` now starts one detached resolver thread per connecting
connection:

- the thread calls `getaddrinfo` and publishes `addrinfo *`/error under a
  mutex, then writes one byte to a pipe;
- the service polls the pipe read end together with sockets; the connect
  deadline covers resolution plus connect;
- the job has two references (thread + service).  Timeout/cancel/close marks
  it abandoned, closes the pipe and drops the service reference; the thread
  frees its result and drops its own reference.  A resolver thread is never
  joined, and a late thread cannot touch a freed connection;
- the thread blocks `SIGPIPE` around its pipe write; macOS sockets set
  `SO_NOSIGPIPE`.

Observed: `--tcp-resolver-delay 2000 --tcp-connect-timeout 200` reports
`timeout` in **0.21 s**, so the evaluator is not blocked by a slow resolver.
Resolver threads are bounded by the 64 connection slots.

### 12.3 Completion memory

`glon_tcp_result` now owns a `data` pointer instead of a 65,537-byte inline
array.  A completed read allocates exactly `read_max` bytes; the CLI frees it
after `tcp/reply`; `pop` clears the queue slot; `destroy` frees anything left.

Measured (`sizeof`): result **336 bytes**, request 65,864 bytes (the write
payload is transient stack space).  The idle 64-entry completion queue is
**21,504 bytes (~21 KiB)**, down from ~4.2 MiB.  Worst-case transient memory
is still bounded: at most 64 completed reads × 64 KiB ≈ 4 MiB, only while
those completions wait to be delivered.  The service's slot table adds about
6 KiB.

### 12.4 Tests

`tests/tcp-g2/run.py` (loopback only, port 9443 for HTTPS, ephemeral TCP peer):

| Check | Result |
|---|---|
| HTTPS handler → TCP echo → browser | PASS |
| Two independent TCP connections opened by one handler | PASS |
| TCP callback → `file/read` callback → response | PASS |
| HTTPS client aborts while the handler waits on a slow TCP peer; a later request succeeds | PASS |
| 8 concurrent HTTPS clients, distinct payloads, independent TCP round trips | PASS |

`make tcp-g2-test` builds `file,http,tcp,loop`; `make tcp-http-test` builds
`http,tcp,loop` and skips the file leg.  `tests/tcp-g1` gained a 13th case:
async DNS bounded by the connect deadline.  All 13 pass, including under
AddressSanitizer (`-fsanitize=address`, leak detection on).

### 12.5 Measurements (`-O2`)

| Build | Binary bytes |
|---|---:|
| minimal | 130,104 |
| `loop` | 130,144 |
| `tcp,loop` | 158,048 |
| `http,tcp,loop` | 335,208 |
| `file,http,tcp,loop` | 357,680 |
| `sec,tcp,loop` | 167,040 |

TCP-02 adds **5,104 bytes** over TCP-01 (`tcp,loop` 152,944 → 158,048) for
the resolver thread/pipe, dynamic completion ownership and the HTTP bridge.
Builds without `tcp` are unchanged; the Makefile adds `-pthread` only for the
TCP module.

### 12.6 Client disconnection

CivetWeb gives the bridge no per-connection liveness call while a handler is
blocked.  The correctness argument is bounded waiting plus response-id
validation: every wait ends at a TCP/DNS deadline, the response is written
after the drain, a dead client makes `mg_write` fail (counted, not fatal), and
`http/respond` only accepts the current request id.  The abort test confirms
the server stays live.  Early cancellation on disconnect would need a
CivetWeb liveness hook; it is an optimisation, not required for correctness.

### 12.7 libcurl CONNECT_ONLY comparison

libcurl offers `CURLOPT_CONNECT_ONLY` plus `curl_easy_send`/`curl_easy_recv`.
It establishes a connection (including TLS) and then hands raw bytes to the
caller.  It is not used here because:

- it is a single-connection easy-handle API; multiplexing and deadlines need
  the multi interface, duplicating the service loop;
- it does not supply Glon's handle table, authority model, per-operation
  queue or partial-write policy;
- it would add a second network stack (and its TLS policy) underneath a
  transport that Firebird's own wire encryption must wrap anyway.

`CONNECT_ONLY` remains a useful reference for a future TLS transport, not a
replacement for `glon_tcp.c`.

### 12.8 Remaining limits

1. **One request per bridge turn.** HTTP requests are served serially, so
   concurrent clients are independent but not simultaneously evaluated.  TCP
   connections are independent (the `/pair` test opens two before reading).
2. **Connect-phase cancellation is by deadline.** `tcp/open` delivers the
   handle only when connected, so `tcp/cancel`/`tcp/close` cannot address a
   connection that is still resolving or connecting.  The connect deadline
   bounds it; an early handle would change the accepted TCP-01 API.
3. **`net` in handlers** remains refused.
4. **Windows** has no TCP module (POSIX `poll`/pipes/pthreads); no-TCP builds
   are unchanged there.
5. **No finalizer**; explicit `tcp/close` is still the contract.
6. **No TLS**; a secure transport is a separate capability.

### 12.9 Decisions added

| # | Decision |
|---|---|
| C11 | TCP joins the bridge pump only; `net` stays out |
| C12 | Detached resolver thread + pipe + two-reference job; deadline, never join |
| C13 | Completion payloads are dynamically owned; no 4.2 MiB reservation |
| C14 | Bridge callback `SIN!` is contained to the request |
| C15 | POSIX CI covers TCP; Windows stays no-TCP |
| C16 | CONNECT_ONLY documented, not adopted |
