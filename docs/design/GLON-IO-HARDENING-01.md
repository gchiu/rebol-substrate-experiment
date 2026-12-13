# GLON-IO-HARDENING-01 — integration hardening after TCP-03A

Status: implemented on branch `io-hardening/01` (base `integration/tcp-bin-03a`
`12a2a0ef`).  Source of the findings: the independent TCP-03A re-acceptance
(`tests/independent/glon-languages-acceptance/reports/GLON-TCP-03A-INDEPENDENT-ACCEPTANCE.md`,
commit `19a609b9` on `design/gpk-2-acct-r`).  Frozen S1 unchanged.  No Glon
Languages, Worlds or Firebird changes.

## REBOL precedent

REBOL's networking and file ports report failure through the port and the
error system; an error inside an awake handler belongs to that handler's
event, not to the whole interpreter loop (R3 `wait`/`awake`).  Cheyenne runs
each request's handler in a worker so that one failing RSP script answers 500
and the server keeps serving.  Glon keeps a single serialized evaluator, so
the equivalent is containment at the host drain: the completion's own request
fails, the resource it named is released, and the drain goes on.  REBOL ports
also carry their own timeouts (`port/timeout`); Glon keeps the I/O timeout per
operation and adds a separate idle limit for pooled connections (below).

## T2 — TCP drain before the module is loaded

`glon.c`'s HTTP service pump drained TCP whenever the transport existed
(`if (tcp_service)`), but `tcp.glon` is only loaded when a source names
`tcp/`.  An HTTPS application without TCP, on a binary built with `tcp`,
therefore failed its first request (`tcp/take-request` undefined → "service
drain failed", 503, server stopped).  Present since TCP-02 (`732a4533`).

Fix: `if (tcp_service && tcp_loaded)`.

## F2 — one callback-containment rule for every asynchronous service

ACCT-R R2 contained a raising sec/SQLite completion callback under
`--http-bridge`; TCP-03A added TCP.  File completions (`io/reply`) still
reported a raising callback as a CLI failure, so one bad file callback stopped
an HTTPS server (exit 2).

Now `callback_outcome` is defined once for file, sec, sqlite and tcp builds,
and `io/reply` uses it.  The rule, for every service:

1. Only an uncaught SIN! raised by the callback, and only under
   `--http-bridge`, is contained.  Parse/resource errors, machine halts and
   every failure without the bridge still stop the CLI (unchanged).
2. The service clears its own bookkeeping before the callback runs
   (`io/reply`, `sqlite/reply`, `sec/reply`, `tcp/reply` already do).
3. The host releases the resource the completion named:
   - TCP: the connection is closed (TCP-03A T1);
   - file: the handle an OPEN/TEMP_OPEN returned, or the handle a READ/WRITE
     used, is closed; a temp handle is discarded (its file removed).  The
     release is a host-side CLOSE/DISCARD with a request id no Glon request
     uses; a stale handle is ignored;
   - sec/SQLite: completions own no handle (statements are finalized by the
     worker before the reply).
4. The owning HTTP request answers 500 if it has not responded; other
   requests are unaffected.

## T3 — TCP-03A ownership missing on Windows

The TCP-03A ownership change (handle on every completion, `last_used_ms`,
`glon_tcp_close_handle`, `glon_tcp_sweep_idle`) was applied to `glon_tcp.c`
only.  `glon_tcp_windows.c` lacked both functions, so every Windows TCP build
of `12a2a0ef` failed to link (GitHub run 49087845880,
`undefined reference to glon_tcp_close_handle / glon_tcp_sweep_idle`).  The
same change is now mirrored in the Winsock transport, site for site.

## F1 — idle timeout for pooled connections

TCP-03A reclaims a connection with no outstanding operation after
`min(--tcp-io-timeout, per-connection timeout)`, so no connection could stay
idle longer than the I/O timeout (30 s by default) — too short for a database
connection pool, and lengthening the I/O timeout to compensate would also
lengthen how long a stuck read may wait.

- `--tcp-idle-timeout MS` (operator ceiling, 1 .. 3,600,000; default 0 = the
  I/O timeout, i.e. TCP-03A behaviour).
- `tcp/open` spec key `'idle MS` (0 .. 3,600,000; 0 or absent = use the
  per-connection `timeout`, as before).
- A connection is reclaimed after `min(idle or timeout, ceiling)` without an
  outstanding operation.  The application can shorten but never exceed the
  operator's ceiling.  The I/O timeout of each operation is unchanged.

The wire request for `tcp/open` gains an eighth field (idle); module and host
change together.

## Tests

`make io-hardening-test` (added to `scripts/ci/gpk2-linux.sh` and the native
suite's TCP step):

- `tests/io-hardening/run.py`, on `file,http,tcp,loop` and `file,http,loop`
  (16 checks): T2; raising whole-file, OPEN, READ and TEMP_OPEN callbacks
  answer 500; ten raising OPENs with `--io-max-handles 4` leave handles
  available; a held handle is closed (later use is stale); no temp files are
  left; 40 concurrent good requests succeed while 20 failing ones answer 500;
  clean exit; without `--http-bridge` a raising callback still stops the CLI.
- `tests/io-hardening/idle.py` (7 checks): TCP-03A default unchanged; `'idle`
  alone is capped; ceiling plus `'idle` keeps a pooled connection across a gap
  longer than the I/O timeout; reclamation after the chosen limit; ceiling caps
  a longer `'idle`; out-of-range ceiling refused.

Controls: the unfixed `12a2a0ef` fails the T2/F2 checks; a build with
containment but without the file-handle release fails the handle checks.
Both suites also pass under ASan/UBSan/LSan.  Existing suites unchanged and
passing (tcp, tcp-g2, tcp-http, tcp-g3, tcp-g4, tcp-stress, bin, config,
https-bridge, https-static, acct-r4, sqlite, io-file, io-file-stream,
io-file-inplace, https-stall, https-g1, g2, g3, g3a).
