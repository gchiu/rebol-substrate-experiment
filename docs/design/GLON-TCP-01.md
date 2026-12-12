# GLON-TCP-01 — native TCP transport foundation

Date: 2026-12-12
Status: **foundation implemented on `tcp-01`**, optional
`MODULES=tcp,loop`. No TLS and no Firebird protocol. Frozen S1 untouched.
Tests: `make tcp-test` — **12/12** at TCP-01 acceptance; TCP-02 raises it to
13 and supersedes the synchronous-DNS and fixed-completion-memory notes below
(see `GLON-TCP-02.md`).

Files:

- `glon_tcp.c` / `glon_tcp.h` — non-blocking host transport;
- `modules/tcp.glon` — port-like Glon vocabulary and request queue;
- `tests/tcp-g1/run.py` — loopback acceptance tests;
- Makefile: optional module, staging and test target.

## 1. Why a port abstraction, not raw socket calls

REBOL's network model is a **port**: `open tcp://host:port` returns a port
value, `port/awake` receives events, `read`/`write` transfer data, and `close`
ends it. A scheme describes the protocol. DocKimbel's Softinnov MySQL driver
(Nenad Rakocevic) is a `root-protocol` port scheme with a binary port, packet
reader and SQL type conversion; Oldes' Rebol-Postgres is a Rebol 3 scheme with
`awake`, a TCP port wrapped by TLS, and extended Parse/Bind/Describe/Execute
messages.

Glon has no `port!` datatype. The closest faithful abstraction is an **opaque
connection handle plus the port vocabulary**: `tcp/open` returns a handle;
`read`, `write`, `state`, `close` and `cancel` operate on it; callbacks are the
Glon equivalent of `awake`; the module owns the state machine. This is
deliberately not a thin `socket()/connect()/send()/recv()` API:

- the host owns the descriptor and never exposes a native pointer;
- one operation per connection is outstanding, so request/response ordering is
  explicit;
- partial reads/writes are visible to Glon, not hidden by a buffering layer;
- connection state, timeouts, cancellation and authority are part of the port
  lifecycle;
- a future `port` dialect can wrap this vocabulary without changing the wire
  layer.

The REBOL precedent also warns against mixing framing into the transport:
DocKimbel's MySQL driver embeds packet framing and SQL text construction in one
port scheme; this foundation keeps framing in Glon modules above the byte
stream.

## 2. Public Glon API

```
tcp/open spec success failure
    spec: reduce [ 'host "H" 'port 3050
                   'timeout 30000 'connect-timeout 10000
                   'max-read 65536 'nodelay 1 'keepalive 0 ]
    success handle

tcp/read conn max success failure
    success [ bytes state ]     ; state: open | eof | closed

tcp/write conn bytes success failure
    success count                ; bytes accepted; may be partial

tcp/close conn success failure
tcp/cancel conn success failure  ; cancels the outstanding operation
tcp/state conn success failure   ; success state word
tcp/set-timeout conn ms success failure
```

Failures are `SIN! 'tcp ID text` where `ID` is one of:

`denied bad-spec dns connect timeout closed reset limit invalid-handle
stale-handle cancelled too-large busy io unsupported`.

`tcp/read` returns an empty string with state `eof` for an orderly peer close;
an abortive close is a `reset` failure. Handles are 16 lowercase hex bytes
(slot + generation); a stale or closed handle is rejected before any native
access.

## 3. Host design

`glon_tcp_service` owns up to 64 connection slots. Each slot has a non-blocking
`fd`, generation, state, one outstanding operation, a deadline and a bounded
write buffer. The CLI drains the Glon queue after each source/callback:

1. take every queued request and execute it;
2. immediate results (state, close, cancel, zero-length/connect-now) reply now;
3. poll all busy sockets with `poll(2)` until an event or the nearest deadline;
4. pop completions and run `tcp/reply`;
5. repeat until no request and no busy connection remain.

A request carries a `tcp_result` with the operation code, so the reply builder
does not need to reconstruct it from the id. A completion queue (64 entries)
allows cancel/close to complete the cancelled operation and the cancelling
request in the same drain.

Properties:

- **Connection establishment**: `getaddrinfo` + non-blocking `connect`; IPv4
  and IPv6; `SO_ERROR` checked at writability.
- **Binary safety**: every payload is copied cell-by-cell into/out of a native
  buffer; embedded NULs are ordinary bytes.
- **Partial I/O**: `recv` returns at most the requested bytes; `send` returns
  the bytes accepted once; the caller loops with `s/slice` or equivalent.
- **Timeouts**: connect and per-operation deadlines; read/write timeout leaves
  the connection open; connect timeout closes it.
- **Cancellation**: `tcp/cancel` completes the outstanding operation with
  `cancelled`; `tcp/close` does the same and closes.
- **Bounded buffering**: `--tcp-max-read`/`--tcp-max-write` cap payloads;
  `--tcp-max-conns` caps slots; no unbounded queue growth.  A
  `--tcp-short-write N` test hook caps one `send` so the partial-write loop is
  exercised deterministically.
- **Authority**: denied unless `--allow-tcp`; optional
  `--tcp-allow-host H` (repeatable) and `--tcp-allow-port N` (repeatable).
- **Multiple connections**: independent slots and poll entries.
- **No protocol parsing**: C sees only byte buffers and socket events.
- **No native pointers**: opaque handles only.
- **Builds without TCP**: no `glon_tcp.c`, no `tcp.glon`, no `tcp/` words, no
  option changes; minimal and loop-only binaries remain.

## 4. Tests and observed results

`make tcp-test` starts loopback servers and runs the real binary. **12/12**:

| Check | Result |
|---|---|
| Fragmented server writes (`A`, `B\0`, `C`) across three reads | PASS |
| Embedded NUL round trip | PASS |
| Orderly disconnect → empty read, state `eof` | PASS |
| Read timeout `SIN! 'tcp 'timeout` | PASS |
| Cancel pending read (`cancelled` + cancel success) | PASS |
| Two independent connections | PASS |
| Nested callback opens a second connection | PASS |
| Network denied by default | PASS |
| `--tcp-max-conns 1` rejects a second connection | PASS |
| Oversized read → `too-large` | PASS |
| Ten open/close cycles with one slot | PASS |
| 256-byte write/read partial path (`--tcp-short-write 64`) | PASS |

The tests use no TLS, no Docker, no database and no root. The harness is
`tests/tcp-g1/run.py`; each case starts a fresh ephemeral loopback server.

## 5. Measurements

Built on 2026-12-12 with `CFLAGS='-std=c17 -fwrapv -O2 -Wall -Wextra'`:

| Build | Binary bytes |
|---|---:|
| `MODULES=` minimal | 130,104 |
| `MODULES=loop` | 130,144 |
| `MODULES=tcp,loop` | 152,944 |

TCP delta: **22,840 bytes** (text +19,653, data +216, BSS +32; the host
service is heap-allocated). `modules/tcp.glon` is 6,223 bytes;
`glon_tcp.c` is 22,924 bytes; `glon_tcp.h` is 4,077 bytes. The default `-O0 -g`
build is larger; the TCP suite runs in about 0.67 s. `./check-frozen-s1.sh`
passes (frozen hash `f90496c2…`).

Worst-case service memory is bounded by the completion queue: 64 entries ×
~65.6 KiB ≈ **4.2 MiB**, plus 64 connection slots. This is suitable for
`general`/`server`/desktop profiles, not the constrained 64K profile;
`tcp` is not selected there.

## 6. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | Port-like opaque handle, not raw socket functions | REBOL precedent; lifecycle, authority, state and cancellation belong together |
| D2 | Host owns non-blocking sockets; Glon owns framing | keeps protocol parsing out of C |
| D3 | One outstanding operation per connection | deterministic ordering, simple timeouts/cancel, matches file/SQLite style |
| D4 | Partial read/write is visible | protocols must own their framing and loops |
| D5 | Deny by default; host/port allow-list | explicit network authority |
| D6 | 64 KiB default read/write cap and 64 connection slots | bounded resource use |
| D7 | Generation-checked 16-byte handles | no native pointer and no stale-handle dereference |
| D8 | Native host-value replies for TCP | binary-safe; the source parser cannot carry arbitrary large byte blocks |
| D9 | No TLS in this capability | TLS belongs to a later secure-transport decision; Firebird wire crypt is application-level |
| D10 | Synchronous DNS in the foundation | loopback tests; moving resolution to a worker is follow-up |

## 7. Known limitations / follow-ups

1. **DNS is synchronous (superseded by TCP-02).** TCP-01 called
   `getaddrinfo` in the drain path. TCP-02 moves it to a detached resolver
   thread with a pipe and the connect deadline.
2. **No finalizer.** A dropped handle leaves a socket until process exit. The
   public contract is explicit `tcp/close`; service destruction closes all.
   A future GC-aware handle table must not hold managed pointers.
3. **One operation per connection.** Concurrent read and write on one socket
   is deliberately not allowed; protocol modules can pipeline at the request
   level or use separate connections.
4. **No TLS.** `tcp` is a plaintext byte stream. A secure transport (TLS)
   should be a separate capability or a documented host extension; Firebird
   SRP + wire crypt will sit above this stream, not replace it.
5. **HTTP server integration.** The TCP module is drained between top-level
   evaluations; `http` handlers run later. A server-side TCP client would need
   the HTTP pump to include the TCP service (a separate increment).
6. **Memory (superseded by TCP-02).** TCP-01 reserved about 4 MiB. TCP-02
   makes read data dynamically owned: the idle queue is about 21 KiB, with a
   bounded transient worst case.
7. **No socket options beyond nodelay/keepalive.** Fine for the transport
   foundation; a database driver may later request keepalive tuning.

## 8. Firebird follow-up: required trusted crypto

The TCP foundation does **not** implement Firebird auth or encryption. The
next milestone still needs:

- `sec/sha1` (SRP `x`, `u`, session key);
- a host-held 1024-bit SRP client (or BN modexp) with SHA-256 proof;
- ChaCha20 (Firebird ChaCha/ChaCha64) with host-held key and IV, and optional
  legacy Arc4 disabled by default;
- secret wiping and host-held key handles; Glon strings cannot be wiped;
- binary/XDR helpers (u16/u32/u64 BE/LE, 4-byte XDR length/padding, hex decode);
- 64-bit/decimal representation decisions shared with the SQL dialect.

TCP is byte-transparent and does not constrain those choices. No Firebird
protocol/auth/encryption code is present in this branch.

## 9. SQL dialect coordination

The binary encoding and database datatype representation must align with
`GLON-SQL-DIALECT-01`
(`viking://resources/glon/engineering-memory/sql-dialect-01.md`). This
foundation deliberately transmits bytes only; it does not define parameter or
row encodings. The separate coordination note
`GLON-TCP-01-SQL-COORDINATION.md` records:

- all values cross TCP as `STRING!` byte sequences; no C datatype layer;
- the proposed `bin` codec for u16/u32/u64 BE/LE/XDR and hex;
- 64-bit values as two 32-bit halves or decimal strings (decision needed);
- decimal, timestamp, blob and NULL mappings are dialect decisions;
- Firebird positional `?` binding will be server-side, never interpolated.

No dialect code was changed.

## 10. Recommendation

Keep `tcp` as an optional capability and use it as the transport for the
Firebird module. Before Firebird, complete the DNS worker and the `bin` codec,
and decide the 64-bit/datatype mapping with the SQL dialect owner. Do not add
TLS or Firebird auth in this layer; keep them separate, testable increments.

## References

- REBOL async network ports: `http://net.rebol.com/docs/async-ports.html`
  (asynchronous `open`, `awake`, `read`/`write`, port states).
- REBOL 3 protocols/schemes:
  `https://www.rebol.com/r3/docs/concepts/protocols-basics.html`.
- Softinnov MySQL driver 1.2.1 (Nenad Rakocevic / DocKimbel),
  `https://www.softinnov.org/rebol/mysql.shtml`: BSD-like; `root-protocol`
  port scheme, binary packet reader, MySQL auth scramble and SQL type
  conversion. Consulted as architectural precedent only; no source copied.
- Oldes Rebol-Postgres, `https://github.com/Oldes/Rebol-Postgres`
  (MIT): Rebol 3 `sys/make-scheme`, `awake`, TCP/TLS wrapper, extended
  Parse/Bind/Describe/Execute. No source copied.
- Firebird feasibility and crypto follow-up: branch `firebird-wire-01`,
  commit `08bfb18`, docs `GLON-FIREBIRD-WIRE-01*.md` (separate worktree).
- SQL dialect proposal:
  `viking://resources/glon/engineering-memory/sql-dialect-01.md`.
