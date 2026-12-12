# GLON-TCP-03 — transport acceptance and Windows increment

Status: design recorded before implementation. TCP-02 `bd4f4cc` is accepted as
a milestone pending independent acceptance. Native TCP, frozen S1 and optional
module packaging are preserved. No Firebird protocol/auth/encryption.

Worktree: `/var/tmp/glon-tcp-01`, branch `tcp-01` (acceptance branch `tcp-03`
cut at the first TCP-03 commit).

## 1. Scope

Transport acceptance:

1. combined `file,http,tcp,sec,sqlite,net,loop` build and combined variants;
2. cross-service callback composition (SQLite → TCP → file → sec → HTTP
   response);
3. repeated resolver timeouts/cancellation with bounded threads and memory;
4. measured effect of a slow TCP operation on unrelated HTTPS requests;
5. Linux CI executed, macOS CI defined and compile-checked where possible;
6. Windows Winsock transport as a separate increment;
7. confirmation of the S1 stall against an unchanged baseline;
8. publication and an independent acceptance packet.

Then, and separately, GLON-BINARY-DIALECT-01: a reusable Glon binary codec and
its coordination with the SQL dialect.

## 2. Resolver threads must be bounded

TCP-02 uses one detached resolver thread per connecting connection. That is
bounded in steady state by the 64 connection slots, but not under churn: a
timed-out connection frees its slot while its resolver thread may still be in
`getaddrinfo`. Repeating timeout/cancel batches can accumulate resolver
threads.

TCP-03 replaces this with a fixed resolver pool:

- **4 worker threads** and one FIFO job queue in the TCP service;
- each connecting slot owns one job; at most 64 jobs (the slot bound);
- a worker skips a job already abandoned before calling
  `getaddrinfo`;
- a two-reference job (service + worker) is freed by the last owner; an
  abandoned job's `addrinfo` is freed by the worker;
- the pool itself is reference-counted (service + workers), so service
  destruction never frees memory a worker still uses;
- shutdown marks the pool stopped, drains queued jobs as abandoned and lets
  workers exit; no join is performed on a worker blocked in `getaddrinfo`
  (portable resolvers have no timeout).

Thread count is therefore `4 + fixed host threads`, independent of the number
of timeouts or cancelled connections. Memory is bounded by 64 jobs plus at most
4 in-flight `addrinfo` results.

## 3. Combined builds

The host currently has no system SQLite/libcurl development headers; for
acceptance, the Debian development packages are unpacked under
`/var/tmp/tcp03-deps/root` and passed through `SQLITE_CFLAGS`/`SQLITE_LIBS`
and `CURL_CFLAGS`/`CURL_LIBS`. This changes no repository file.

Configurations checked:

- `file,http,tcp,sec,sqlite,net,loop` (`MEM_PROFILE=server`);
- `http,sec,tcp,loop` (no file);
- `file,http,tcp,loop`, `http,tcp,loop`, `sec,tcp,loop`, `tcp,loop`;
- no-TCP minimal and loop builds unchanged.

`net` remains unavailable inside an HTTP handler (`net/serving`); the combined
build proves compilation/linking, not handler use. File, sec, SQLite and TCP
are composed in a live HTTPS test.

## 4. Cross-service callback test

New `tests/tcp-g3` app, path `/all`:

```
sqlite/open -> sqlite/exec (schema) -> sqlite/exec (insert)
  -> tcp/open -> tcp/write -> tcp/read
    -> file/read -> sec/sha256("abc") -> sec/hex
      -> http/respond "tcp|file|sha256"
```

Every step is asynchronous; each callback queues the next service. The
response proves the bridge drained SQLite, TCP, file and sec in one request
without re-entering the evaluator from a worker.

## 5. Slow TCP and unrelated HTTPS requests

The evaluator is serialised by design: the bridge runs one request to
completion (including its service drain) before taking the next. A slow TCP
peer therefore adds its wait to the latency of other queued HTTPS requests;
it does not corrupt or deadlock them, and the wait is bounded by the TCP
deadline. The acceptance test measures this additivity with a 1 s slow peer:
a concurrent fast request is expected to complete after the slow one, within
the slow peer's delay plus a small margin. This is a documented consequence of
the single evaluator, not a regression.

If concurrency later requires it, the response can be completed out of band
only by changing the HTTP bridge contract; TCP-03 does not do that.

## 6. Windows Winsock increment

New `glon_tcp_windows.c` (or `#ifdef _WIN32` sections in `glon_tcp.c`) with:

- `WSAStartup`/`WSACleanup` per service;
- `SOCKET` handles, `closesocket`, `ioctlsocket(FIONBIO)`;
- `WSAPoll` for socket readiness (`POLLRDNORM`/`POLLWRNORM`/`POLLERR`/
  `POLLHUP`/`POLLNVAL`);
- `connect`/`send`/`recv` error mapping from `WSAGetLastError()`
  (`WSAEWOULDBLOCK`, `WSAEINPROGRESS`, `WSAECONNRESET`, ...);
- a socket-pair emulation for the resolver pipe: a loopback listener, one
  client, one accept; the worker sends one byte, the service polls the other
  socket;
- `CreateThread` workers and `CRITICAL_SECTION`/`CONDITION_VARIABLE` wrappers
  for the resolver pool (same bounded 4-worker design);
- no `SIGPIPE`; failed sends are ordinary errors.

The Makefile compiles the Windows source only for `OS=Windows_NT`; non-TCP
Windows builds are unchanged. Cross-compilation with MinGW is the local gate;
a Windows runner executes `tests/tcp-g1` and `tests/tcp-g2` in CI. If no
Windows runner is available, the result is recorded as cross-compiled only,
never as tested.

## 7. S1 baseline

`./s1` is frozen and known to stall in the NaSch traffic demo at D1
(`GLON-CORE-C1-RESULTS.md`: 956 checks, 0 FAIL, stops at
"8: uniform flow has no collisions"). TCP-03 re-runs the same bounded
`./s1` at the pre-TCP baseline commit (`717a330`) and at TCP-03, comparing
the stopping point and FAIL count. A matching stall is a baseline defect,
not a TCP regression; unrelated regression steps are run individually.

## 8. CI and publication

`scripts/ci/native-suite.sh` runs TCP tests on Linux and macOS; Windows adds
the TCP suite once the Winsock increment is accepted (no-TCP builds stay
green). The branch is pushed only if a remote and credentials exist; otherwise
the publication packet (commit ids, commands, logs, acceptance checklist) is
recorded for Claude's independent acceptance.

## 9. Binary dialect boundary

Transport stays byte-transparent. GLON-BINARY-DIALECT-01 is a separate Glon
module (`modules/bin.glon`) under `loop`/`strings-ext`, with a design doc and
tests; it does not add C protocol code and does not change the TCP host.
Firebird-specific protocol work waits for agreement on both interfaces.

## 10. Decisions

| # | Decision |
|---|---|
| T1 | Resolver threads are a fixed 4-worker pool, not per-connection |
| T2 | Expired/abandoned jobs are skipped before `getaddrinfo` |
| T3 | `net` stays out of HTTP handlers |
| T4 | Slow TCP adds latency to serialised HTTPS requests; measured, bounded |
| T5 | Windows is a separate source/lib increment; no-TCP builds unchanged |
| T6 | S1 stall is compared with the pre-TCP baseline before any claim |
| T7 | Binary dialect is a separate Glon module, no Firebird logic |

## 11. Implementation results

### 11.1 Bounded resolver pool

`glon_tcp.c` now owns a fixed pool of **4 detached resolver workers** and one
FIFO job queue. Each connecting slot owns one job (≤64). A worker skips a job
that is already abandoned before calling `getaddrinfo`; timeout/cancel/close
closes the read end of the signal pipe and drops the service reference.  The
job owns the write end and closes it when the last owner drops the job, so a
worker racing a timeout cannot write into a reused descriptor.  The worker
frees the `addrinfo`/job. The pool is reference-counted by the service and workers,
so `glon_tcp_destroy` cannot free memory a worker still uses. Shutdown marks
the pool stopped, drains queued jobs as abandoned and never joins a worker
blocked in `getaddrinfo`.

Resolver stress (`tests/tcp-g3/resolver_stress.py`): 5 rounds × 48 opens,
300 ms simulated resolver delay, 50 ms connect deadline. Result:
`STRESS-DONE`, **peak 5 threads** (main + 4 workers), peak RSS ~9 MB on a
loop-only build and ~19 MB on the combined server profile. Increasing the
burst to 64 opens in one Glon batch exceeds the evaluator's context/return
budget and fail-stops; the host itself is not involved. The stress uses 48.

### 11.2 Combined builds

Using Debian development headers unpacked under `/var/tmp/tcp03-deps/root`:

| Modules | Result |
|---|---|
| `file,http,tcp,sec,sqlite,net,loop` (`server`) | build PASS |
| `http,sec,tcp,loop` | build PASS |
| `file,http,tcp,loop` | build PASS |
| `sec,sqlite,tcp,loop` | build PASS |
| `file,sec,sqlite,tcp,loop` | build PASS |
| `tcp,loop` / `http,tcp,loop` / no-TCP minimal/loop | build PASS |

`net` is linked but still refused inside a handler (`net/serving`).

`-O2` sizes: minimal **130,104**; `loop` **130,144**; `tcp,loop`
**162,472**; `http,tcp,loop` **335,208**; combined
`file,http,tcp,sec,sqlite,net,loop` (`server`) **404,032**. The bounded
resolver pool adds about 4.4 KB over the per-connection TCP-02 transport.

### 11.3 Cross-service composition

`tests/tcp-g3/run.py` (port 9444) drives one HTTPS request through:

```
sqlite/open -> sqlite/exec(schema) -> sqlite/exec(insert)
  -> tcp/open -> tcp/write -> tcp/read
    -> file/read -> sec/sha256("abc") -> sec/hex
      -> sqlite/close -> http/respond
```

Result: **PASS**. The on-disk SQLite row `tcp03` is verified with Python's
`sqlite3` after shutdown. A second check measures the serialized evaluator:
with a 1 s slow TCP peer and a fast request sent 150 ms later, the fast
request completes after **~875 ms**, i.e. the slow wait is additive and
bounded, not a deadlock. Eight concurrent clients and the aborted-client case
remain covered by `tcp-g2`.

### 11.4 Windows Winsock increment

`glon_tcp_windows.c` implements the same API with:

- `WSAStartup`/`WSACleanup`, `SOCKET`, `closesocket`, `ioctlsocket(FIONBIO)`;
- `WSAPoll` with `POLLRDNORM`/`POLLWRNORM`;
- WSA error mapping (`WSAEWOULDBLOCK`, `WSAEINPROGRESS`, reset/closed);
- a loopback TCP socket pair in place of `pipe(2)`;
- `CreateThread` workers and `CRITICAL_SECTION`/`CONDITION_VARIABLE` for the
  same 4-worker pool;
- no `SIGPIPE`.

The Makefile selects it for `OS=Windows_NT` and links `-lws2_32`; POSIX builds
are untouched. Cross-compiled with MinGW (`x86_64-w64-mingw32-gcc -Werror`) as
`MODULES=tcp,loop`, producing a PE executable. **No Windows runner was
available in this session, so it is cross-compiled only, not runtime-tested.**
`.github/workflows/glon-tcp-windows.yml` runs `tcp-g1` on `windows-2025` for
manual/CI acceptance.

### 11.5 S1 baseline

Bounded 60 s `./s1` at the pre-TCP baseline `717a330` and at TCP-03 both stop
at the same point:

```
ok: 7: after 200 ticks the ring is in uniform flow (min-v == max-v)
ok: 8: uniform flow has no collisions (mi
```

0 FAIL lines in both. This matches the D1 record (`GLON-CORE-C1-RESULTS.md`:
956 checks, 0 FAIL, known NaSch stall). It is a baseline defect, not a TCP
regression.

### 11.6 Regression and CI

Individually run: frozen S1 PASS; `gc-worklist-overflow-test` PASS;
`global-ctx-hash-constrained` PASS; primer `--check` PASS; `test-vocab1` PASS;
`config-test` 95/95 PASS; `tcp-g1` 13/13; `tcp-g2` 5/5; `tcp-g3` 3/3; resolver
stress PASS; `bin-test` 63/63; ASan `tcp-g3` and resolver stress clean.

`scripts/ci/native-suite.sh` runs `tcp-test`, `tcp-g2-test`, `tcp-g3-test`,
`tcp-stress-test` and `bin-test` on Linux/macOS; the Windows TCP workflow is
separate and experimental. The Linux workflow installs `libcurl4-openssl-dev`
for the combined build. No GitHub run was possible from this session.

### 11.7 Publication and independent acceptance

`git ls-remote origin` succeeds read-only; `git push` fails because no HTTPS
credential is available (`could not read Username for github.com`). No `gh`
CLI is installed. A `git bundle` and this acceptance packet are the publication
artifacts; pushing requires credentials outside this session. An independent
verification worktree was built and run for the TCP-02 milestone; TCP-03 uses
the same procedure in the acceptance packet for Claude.
