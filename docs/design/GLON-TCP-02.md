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
