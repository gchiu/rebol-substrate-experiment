# Glon Worlds development base

**What this is:** a **validated Glon runtime base for new Worlds development**
on Linux (glon-development, Debian 13 amd64).

**What this is not:** a compatible replacement for the deployed W5.7 Glon
Worlds server (K3). That has **not** been established. The W5.7 application
needs host modules this base does not have (section 6). Production
(glon-server, W5.7) and the existing W5.x worktrees on glon-development are
not touched by this base.

## 1. Source

| | |
|---|---|
| Repository | `https://github.com/gchiu/rebol-substrate-experiment.git` |
| Branch | `development/glon-worlds-base` (no CI trigger; not merged into `main`) |
| Verified base | tag **`glon-worlds-dev-base-1`** = `aaf2bf88496338a5478195519f8f9f347b913ebc` (the runtime); the branch adds only this directory |

**Lineage:**
- **K2:** GLON-C3-3 `f93216a0`, on the common core K1 `f2916791` (VOCAB-1 lexical binding, View, five-platform CI).
- **GPK-1 R2** `920ae249`:
  - allocator policy A2;
  - server-https `SITES=after-worklist SITE_CAP=1024`.
- **GPK-1 R3** `dd8344e8`: native host values, `--host-bridge native|source`.
- **TASK-ITER-1** `60b4fff0`…`aaf2bf88`:
  - `MODULES=loop`;
  - the task garbage-collector correction GC-STALE-TREC.
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`, checked by every build.

## 2. Build on glon-development

**Dependencies**, pinned in GPK-1 R0 and recorded in `$GLON_DEPS/MANIFEST`:
- gcc 14.2 and GNU make 4.4.1 (Debian 13);
- system `libssl-dev` 3.5.9-1~deb13u1 (for `MODULES=http`), `libsqlite3-0`, `libcurl4t64`;
- the unpacked headers of `libsqlite3-dev` 3.46.1-7+deb13u2 and `libcurl4-openssl-dev` 8.14.1-2+deb13u7 in `~/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2`. Only the build's dependency probe uses them; no module of this base links SQLite or curl.

**Environment variables:**

| Variable | Default | Notes |
|---|---|---|
| `GLON_DEPS` | the directory above | |
| `CFLAGS` | `-std=c17 -fwrapv -Wall -Wextra -O0 -g` (a debug build, the repository default) | set it for an optimised build |

**Commands.** Clone into a new directory; it must not be any existing `~/repos/glon-worlds-*` tree:

```sh
cd ~/repos
git clone --branch development/glon-worlds-base \
    https://github.com/gchiu/rebol-substrate-experiment.git glon-worlds-base
cd glon-worlds-base
git log -1 --format='%H %s'
sh distributions/worlds/build-base.sh                  # MODULES=task,loop (required base)
sh distributions/worlds/verify-base.sh ./glon          # about 4.5 minutes here (-O0)
sh distributions/worlds/build-base.sh file,http,task,loop
sh distributions/worlds/verify-base.sh ./glon
```

**Result:**
- The executable is `./glon` in the repository root.
- Its libraries are copied to `./glon-lib/`; `glon` finds them beside itself, so move both together.
- `.glon-config` records the modules, profile and flags of the last build. Each build replaces `./glon`.

**`verify-base.sh` checks that `glon`:**
- starts;
- loads `task.glon` and `loop.glon`;
- runs three million-step loops at constant return-stack depth (a 35-level recursion still fits at the last step);
- raises SIN! `'type` on a bad argument;
- interleaves two tasks yielding at every step (exact witness);
- survives forced collections after deeper yields, with task-local indices;
- runs a 20-level recursion at the end of a 20,000-step yielding loop.

**Deeper Linux checks** (each a few minutes):

```sh
make task-runtime-test   # task runtime, GC roots (group G), TREC_RESP negative control (5 min)
make task-iter-test      # loop suite: constrained, desktop-4m, server-https (15 min)
make task-iter-cli-test  # the real glon with MODULES=loop and loop,task (rebuilds ./glon)
```

`scripts/ci/native-suite.sh` runs the whole Linux suite (35 steps; about 25 minutes).

## 3. Running programs

```sh
./glon program.glon [more.glon ...]
```

- Files load in order. `task.glon` loads when a source names a task word (`spawn`, `run-tasks`, `task-wait`, `tasks/`), and spawned tasks run after the last file has loaded.
- `print` prints integers only. The file's last value is printed unless it is `none`.
- Options: `./glon --help` lists them:
  - HTTP: `--http-bind ADDR`, `--http-cert FILE`, `--http-max-body N`, `--http-max-requests N`, …;
  - files: `--io-root DIR`, `--allow-file-read`, `--allow-file-write`;
  - `--host-bridge source|native`.

## 4. Host capabilities of this base

| Capability | How |
|---|---|
| Core language | VOCAB-1 lexical binding and vocabularies; `func`, closures, `judge`/`raise` (SIN!), strings (`s/…`), `json.glon` and `web.glon` (load as files) |
| `MODULES=task` | cooperative tasks (`spawn`, `yield`, `task-wait`/`task-wake`, `task-cancel`, `task-resp-*`). **3 task slots** in server-https; 3,400-cell stacks each; recursion about 27 levels in a task |
| `MODULES=loop` | `loop/while cond body`, `loop/repeat n body`, `loop/range 'word lo hi body` (half-open, ascending). Constant return-stack depth, in the caller's context, across `yield`. 778 code cells. `loop` + `task` fits only server-https (2,678 cells left) |
| `MODULES=file` | host-mediated asynchronous file I/O (`file.glon`, `file-stream.glon`) |
| `MODULES=http` | CivetWeb HTTPS listener (OpenSSL 3); **synchronous** request dispatch to Glon (G1–G3A), one request at a time |
| Host values | `--host-bridge native` builds replies and requests as values (R3). The default is still `source` |

## 5. Known limitations

1. **HTTP source-path defect (open).** With the default `--host-bridge source`, a request whose body, path, query or a header value exceeds **511 bytes** is answered 500, and **the HTTP server stops**. **Run HTTP builds with `--host-bridge native`**, which handles these exactly. Record: `issue-http-source-511`.
2. **No task-mode HTTP.** Handlers run synchronously in the main world; tasks run only after the files load (R4 is not done).
3. **Recursion is bounded:** about 40 levels in the main world and 27 in a task. `task.glon`'s `repeat` is recursive (40 / 28 iterations). Use `loop/*`.
4. **Code space** in server-https after file, http, task, json, web and loop: 1,531 cells free.
5. **Windows `print`** truncates integers beyond ±2³¹. Not relevant on Linux, and values are exact.
6. **Platforms:** the runtime (`aaf2bf88`) passes the five-platform native matrix and the WASM validation (section 7). The Worlds deployment target is Linux only.

## 6. Compatibility with W5.7 Glon Worlds (K3): checklist

The deployed W5.7 server is K3 `a3afab2c` (binary `bb2c249a`). This base does **not** run the W5.7 application unchanged. Re-express each item on this base; do **not** merge K3 wholesale.

- [ ] **`sec` host module** (K3 `glon_sec.c/.h`, `modules/sec.glon`): absent.
- [ ] **`sqlite` host module** (K3 `glon_sqlite.c/.h`, `modules/sqlite.glon`): absent. The pinned SQLite headers are ready (`GLON_DEPS`). See also `issue-sqlite-reply-512-unconfirmed`: values of 512 bytes or more on the source bridge.
- [ ] **`preview`/media host module** (K3 `glon_preview.c`, `glon_media.c`): absent.
- [ ] **`fetch`:** `modules/fetch.glon` is present, but no fetch host is built here. Check what W5.7 uses (curl headers are pinned).
- [ ] **I/O pump changes of W5.7 (F) in `glon.c`:** not ported.
- [ ] **Task-mode HTTP (R4):** not done; needed if Worlds handlers wait on file, SQLite or sec replies.
- [ ] **VOCAB-1 binding:** K3 has none. A function's set-word now makes a local unless the global is visible in the same source or is a data global of an earlier source; qualified names resolve lexically. **Audit the Worlds Glon sources** for assignments to globals made in other files (use `set 'name value`).
- [ ] **Host bridge default:** K3's HOST-1C uses native values. Here the default is `source`, so pass `--host-bridge native`.
- [ ] **GC-STALE-TREC:** fixed here, present in K3 (presumably; K3 not checked). Re-test any W5.7 code that relied on behaviour around collections in tasks.
- [ ] **Capacities:** same code area (20,480), 3 tasks, 1,024 sites; symbols 2,048 here against 1,024 in K3. Re-measure the Worlds application's sites, globals and code here.
- [ ] **Data, configuration and deployment** (systemd unit, Caddy static shell, application data) stay with W5.7. Nothing here reads or writes them.

## 7. Verification

### 7.1 Cross-platform CI of the runtime, `aaf2bf88` (tag `glon-worlds-dev-base-1`)

| Run | Result |
|---|---|
| Native matrix 46716496062 | **success**: linux-x86_64, linux-aarch64, windows-x86_64, macos-arm64, macos-x86_64 (macOS x86-64 18:35–19:27 UTC). Covers the native suite (35 steps), including the task runtime with the GC-STALE-TREC correction and the loop suites |
| WASM validation 46716495761 | **success** (11/11; compared with R3 `dd8344e8`) |

### 7.2 Linux on glon-development (2026-12-02)

Fresh clone of commit `b0ee0bdd`, the base this document describes, in a scratch directory with the commands of section 2. The later commit that adds this section changes only this file.

| Check | Result |
|---|---|
| `build-base.sh` (task,loop) | built; frozen S1 OK |
| `verify-base.sh` (task,loop) | PASS (4 min 21 s) |
| `build-base.sh file,http,task,loop` | built; links `libssl.so.3` / `libcrypto.so.3` (system OpenSSL 3.5.9) |
| `verify-base.sh` (file,http,task,loop) | PASS (4 min 29 s) |
| `make task-runtime-test` | 77/77 on server-https and desktop-1m; TREC_RESP negative control detected on both |
| `make task-iter-test` | constrained 62/62, desktop-4m 62/62, server-https 80/80 |
| `make task-iter-cli-test` | PASS (loop; loop,task; a build without the module) |

## 7. Provenance

- **Reports:** `GPK-1-R2-REPORT.md`, `GPK-1-R3-REPORT.md`, `TASK-ITER-1-REPORT.md`, `TASK-ITER-1-CORRECTION-REPORT.md` (owner's diagnostics tree).
- **OpenViking:** `viking://resources/glon/engineering-memory/` (`task-iter-1-correction`, `issue-http-source-511`, `gpk-1-r3-host-values`, `gpk-1-r2-implementation`).
- **Linux acceptance of `aaf2bf88`:** native suite 35/35; `profile-check`, `profile-reject-check`, `profile-common-test` and `mem-diff-test` pass; frozen S1 OK.
