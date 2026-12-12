# GLON-TCP-03 — acceptance packet

Prepared: 2026-12-12. Branch `tcp-03` = `8636c9d` (design starts at
`305515f`; TCP-02 `bd4f4cc` accepted as the milestone). No Firebird protocol.

## Commits

| Commit | Content |
|---|---|
| `305515f` | TCP-03 acceptance/Windows design |
| `9fbeec5` | bounded resolver pool, Winsock source, tcp-g3 + stress, CI |
| `41d100f` | GLON-BINARY-DIALECT-01 module, vectors, docs |
| `963b36d` | acceptance/publication packet |
| `255c9d9` | defer Windows WSACleanup while resolver workers may run |
| `cabcfbd` | independent-acceptance errata: resolver write end, Winsock pfd, i64 range |
| `8636c9d` | review nits: dec-digit guard, resolver-pipe wording |

## Environment

- Linux x86_64, Debian trixie, gcc 14, Python 3.13.
- No system SQLite/libcurl headers: Debian `libsqlite3-dev`,
  `libcurl4-openssl-dev`, runtime packages extracted under
  `/var/tmp/tcp03-deps/root` and passed as
  `SQLITE_CFLAGS/SQLITE_LIBS/CURL_CFLAGS/CURL_LIBS`.
- MinGW-w64 cross-compiler available; no Wine and no Windows runner.
- GitHub remote is readable; push has no credentials and `gh` is absent.

## Reproduce

```sh
cd <checkout of 255c9d9>
./check-frozen-s1.sh

make tcp-test            # tcp,loop
make tcp-g2-test         # file,http,tcp,loop
make tcp-g3-test         # file,http,tcp,sec,sqlite,net,loop, server
make tcp-stress-test     # tcp,loop, general, /proc sampling
make bin-test            # loop, general, pure Glon codec
make config-test
```

Expected:

| Check | Observed |
|---|---|
| frozen S1 | PASS, `f90496c2…` |
| `tcp-test` | 13/13 |
| `tcp-g2-test` | 5/5 (HTTPS→TCP, pair, TCP→file, abort, 8 clients) |
| `tcp-g3-test` | 3/3 (SQLite→TCP→file→sec, slow-TCP latency ~875 ms, DB row) |
| `tcp-stress-test` | PASS, peak 5 threads, RSS ~9 MB (loop) / ~19 MB (server) |
| `bin-test` | 66/66 |
| `config-test` | 95/95 |
| `gc-worklist-overflow-test`, `global-ctx-hash-constrained`, primer, `test-vocab1` | PASS |

Windows:

```sh
make glon MODULES=tcp,loop CC=x86_64-w64-mingw32-gcc OS=Windows_NT
file glon.exe        # PE32+ x86-64
```

Cross-compiles with `-Werror`; **runtime not tested here**.
`.github/workflows/glon-tcp-windows.yml` is the Windows gate.

Combined builds (all PASS): full `file,http,tcp,sec,sqlite,net,loop`;
`http,sec,tcp,loop`; `file,http,tcp,loop`; `sec,sqlite,tcp,loop`;
`file,sec,sqlite,tcp,loop`.

Independent clean worktree at `963b36d`/`41d100f`: frozen, g1, g2, g3,
stress, bin, config, and the MinGW cross-build all passed with matching
sizes.  `255c9d9` only defers Winsock cleanup on Windows.

## S1 baseline

Pre-TCP `717a330` and TCP-03 both stop a 60 s `./s1` at:

```
ok: 8: uniform flow has no collisions (mi
```

0 FAIL lines. Same known NaSch stall as `GLON-CORE-C1-RESULTS.md`; not a TCP
regression. `make test` as one command therefore does not finish.

## Measurements (`-O2`)

minimal 130,104; `loop` 130,144; `tcp,loop` 162,472; `http,tcp,loop`
335,208; full combined (`server`) 404,032; Windows TCP PE 388,873.
`modules/bin.glon` 12,592 bytes.

## Known limits

1. HTTP is serialised: a 1 s slow TCP request delays an unrelated request by
   about 0.87 s. Measured, bounded by TCP deadlines, not a deadlock.
2. `net` is linked but refused inside handlers.
3. Windows is cross-compiled only; runtime acceptance needs the workflow or a
   runner.
4. Connect-phase cancellation remains deadline-only (`tcp/open` returns the
   handle after connect).
5. A single Glon batch of 64 simultaneous opens exceeds the evaluator's
   context budget; the resolver stress uses 48. The host table still supports
   64 connections opened incrementally.
6. No TLS, no finalizer, no Firebird auth/encryption.

## Publication

No push credential is available. Artifacts for publication:

- this packet;
- `git bundle` of branch `tcp-03` at `8636c9d`;
- the design records under `docs/design/` and the OpenViking resources.

## Independent acceptance checklist for Claude

- [ ] Check out `41d100f` in a clean worktree; confirm frozen S1.
- [ ] Run the six `make` targets above (Linux/macOS).
- [ ] Confirm `tcp-g3` response text and the SQLite row `tcp03`.
- [ ] Confirm resolver stress peak threads ≤ 12 and no thread growth.
- [ ] Compare `./s1` bounded output with `717a330`.
- [ ] Run the Windows TCP workflow; record runtime result.
- [ ] Review `modules/bin.glon` against the SQL dialect value map.
- [ ] Answer the seven coordination questions in
      `GLON-BINARY-DIALECT-01-SQL-COORDINATION.md`.
- [ ] Approve or reject the binary/dialect interface before Firebird work.

## Independent acceptance errata (fixed in `cabcfbd`)

An independent reviewer reproduced every Linux figure and found:

1. **Resolver write-end race (D1).** The worker could write one byte after
   the service closed both pipe ends, potentially into a reused descriptor.
   Fixed: abandon/collect close only the read end; the job owns the write end
   and `job_unref` closes it when the last owner drops the job.  The job
   allocation failure path closes both ends itself.
2. **Winsock uninitialised poll handle (W1).** `tcp_sock pfd` was assigned
   only in the resolving branch.  Fixed: `tcp_sock pfd = c->fd;`.  The source
   now cross-compiles with `-O2 -Werror`.
3. **Winsock EINTR (W2).** Use `WSAGetLastError()` rather than `errno`.
4. **WASM claim.** `[hi lo]` is native-only because each half is a `u32` and
   the WASM profile's ±2^27 range cannot represent the constants.  Corrected.
5. **i64 decimal range.** `i64-from-text` now rejects `2^63` and
   `-2^63-1` (three added vectors; 66 total).

Windows remains **cross-compiled only**: no Windows runtime was available.
The Windows workflow is still the acceptance gate.  The Firebird/binary
interface remains a proposal awaiting a SQL dialect document.
