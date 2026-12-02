# GPK-2: capability and vocabulary inventory, and revised distributions (review)

Status: **read-only architecture review; nothing changed.** No runtime, menu,
catalogue or preset change, and no builds or CI. Sources:
- this branch, `design/gpk-2-build-config` (`415090df`, based on the
  verified baseline `aaf2bf88`);
- `origin/development/glon-worlds-base` (`9707dad7`, which is `aaf2bf88`
  plus the Worlds distribution scripts);
- the Worlds application line: `origin/integration/glon-worlds-c2p`,
  `vps/glon-http-h3e`, `experiment/glon-host-1c`;
- PARSE: `glon-parse-deploy`, `glon-parse-text-deploy`;
- View: `view/` here, `integration/c2-view`, `view/gv-port-1`;
- games: `glon-game-kit-gk0`, `glon-raylib-host-poc`, `glon-doom-g5a`.

**Evidence tags:**
- **[M]** measured and recorded in this repository: the GPK-2 catalogue,
  `GLON-VIEW-CORE-V2.md`, C4 cost tests;
- **[S]** read from source;
- **[A]** estimate, to be measured before any decision.

"GPK-2 selectable" means it can be chosen today in `config/options`,
`config/libraries` or `config/targets`.

## 1. Inventory

### 1.1 Core language and built-in vocabulary (core; every profile)

| Item | State | Lives in | GPK-2 | Code cells |
|---|---|---|---|---|
| S1 (7 ops), R0 evaluator, GC, SIN! errors, M1 task mechanism | implemented, frozen at Alpha | core (`s1.c`, `r0_s1_runtime.c`) | always | runtime 12,891 (64K) / 12,945 [M] |
| Natives: `+ - * / = < <= > >= do either func invoke reduce return values print mk-string raw judge raise create-sin sin? sin-id sin-arg sin-type`; `masm` (raw S1) | implemented | core | always | in runtime |
| `prelude`: `get lambda does block-len block-at select select-at mk-string` | implemented | Glon library | always (core) | 416 [M] |
| `binding`: `set` (computed global name) | implemented | Glon library | always (core) | 67 [M] |
| `case` (first-match conditional) | implemented, tested (`lib1`/vocab1 sessions) | Glon library `demo/shop/case.glon` | **no** | part of ≈424 below [M] |
| `numbers` (`n/min n/max n/abs n/sign n/clamp n/between? n/digits n/sum`) | implemented | Glon library `demo/shop/numbers.glon` | **no** | part of ≈424 [M] |
| `block` (`block-set!` checked, `block-set-raw!`, `managed-ref?`) | implemented (GLON-VIEW-CORE-V2) | Glon library `demo/shop/block.glon` | **no** | 42 [M] |

The language has **no** general `type?`, no dynamic block append, no loop
syntax and no source string escapes, by design (AGENTS.md).

### 1.2 Strings

| Item | State | Lives in | Deps | GPK-2 | Code cells |
|---|---|---|---|---|---|
| `strings`: `s/+ s/length s/print` | implemented | Glon library (core) | prelude | always | 304 [M] |
| `strings-ext`: `s/at s/slice s/span s/scan-set s/from-int` | implemented | Glon library | prelude, strings | yes (extra library; loaded by file, http, task) | 504 [M] |
| `strings-text` (GLON-LIB-1): `s/find-byte s/find-range s/find s/starts-with? s/split s/join s/lower s/upper` (bytes, ASCII case) | implemented; `lib1-test` 47/47 in 64K/1M/4M [M] | Glon library `demo/shop/strings-text.glon` | strings-ext, list | **no** | part of ≈424 [M] |

### 1.3 Parsing, pattern matching, text processing

| Item | State | Lives in | GPK-2 | Code cells |
|---|---|---|---|---|
| Block PARSE (`parse input rules`; `skip alt opt some any`; full-match, zero-width guard) | implemented, Alpha, tiny | Glon library `demo/shop/parse.glon` (3.2 KB) | **no** | not measured |
| String PARSE, Stage 1 Rebol 2 subset: literals (case-insensitive), sequence, alternatives, some/any/opt, skip, to/thru, end, charset, copy, set, exact/bounded; rules encoded as Glon values | **experimental**: browser playground (`experiments/glon-parse-web`, deployed at /parse), not in the CLI library set | Glon library `experiments/glon-parse-web/parse.glon` (14 KB; uses `masm`) | **no** | not measured |
| `strings-text` searching/splitting (above) | implemented | Glon library | **no** | ≈424 group [M] |
| `web`: URL-decode form values, HTML escape, case-insensitive prefix | implemented | Glon library `modules/web.glon` | yes | 0 (loader only) [M] |
| `file-stream`: bounded streaming find/replace over files | implemented | Glon library | with `file` | 0 [M] |
| `file-replace`, `recipe-0004` (cookbook find/replace-first) | implemented (cookbook) | Glon library | **no** | not measured |

There is **no regular-expression engine and no Unicode-aware text
processing.** Strings are bytes, and case conversion is ASCII only.

### 1.4 Iteration

| Item | State | Lives in | GPK-2 | Code cells / profiles |
|---|---|---|---|---|
| Recursion | core | core | always | return-stack bound |
| `loop/while loop/repeat loop/range` (constant depth, works across `yield`) | implemented, **provisional** (TASK-ITER-1) | Glon library `modules/loop.glon` + `MODULES=loop` | yes (`loop`) | 778 [M]; with task, fits only server-https |
| `repeat` in `task.glon` | implemented, bounded (≈40) | Glon library | with task | in task |
| `list/each list/filter list/find`, `loop/until` (in `list.glon`) | implemented | Glon library `demo/shop/list.glon` | **no** | ≈424 group [M] |

### 1.5 Data processing

| Item | State | Lives in | GPK-2 | Code cells |
|---|---|---|---|---|
| JSON (`json/decode encode object? object-get array? string? null? number-text`, constructors); depth 16, 32 items per container (`json/max-items`) | implemented | Glon library `modules/json.glon` (39 KB) | yes | 1,214 [M] |
| `list` (growable indexed collection: `new from length append at put remove clear truncate each find filter …`) | implemented | Glon library `demo/shop/list.glon` | **no** | ≈424 group [M] |
| Shared set (prelude, binding, strings, strings-ext, case, block, list, strings-text, numbers) in a 64K session | measured | | | 1,266 code free; 142/256 globals; 115 sites; loader 13,124/14,800 [M] |

The "≈424 group" is case, block, list, strings-text and numbers together:
2,194 free with core only, minus 504 for strings-ext, minus 1,266 free with
the whole set [M] (the runtime changed by one cell between the two
measurements). Note the 64K **loader** is nearly full with this set
(13,124 of 14,800).

### 1.6 File I/O

| Item | State | Lives in | Deps / profiles | GPK-2 |
|---|---|---|---|---|
| Asynchronous host file I/O (`io/open read write close`, `file/read file/write`), one outstanding request, root and permission grants (`--io-root`, `--allow-file-read/-write`) | implemented, supported (Linux, macOS, Windows) | C host module `glon_io_file*.c` + Glon `file.glon`, `file-stream.glon` | pthreads; every profile | yes (`file`) |
| Atomic writes (`io/temp-open io/commit io/discard`) | implemented | Glon library `modules/file-atomic.glon` | with file | **no** |

### 1.7 HTTP/HTTPS client

| Item | State | Lives in | Notes | GPK-2 |
|---|---|---|---|---|
| Glon Fetch: brokered download of a URL to an app-owned file | **experimental** (D7–D9 desktop) | `glon-desktop` host (`desktop/glon_desktop.c`, runs `curl`) + `modules/fetch.glon` (request encoder only) | desktop host only, not the `glon` CLI; download-to-file, Glon never receives the response; needs `net/connect` and `file/app-write` grants | **no** |
| In-language HTTPS client for `glon` | **missing** | | | **no** |
| `net/connect` | **proposed** (GLON-HOST-CAPABILITIES, core capability list) | | | |

**The `http` module is a server only.** It has no client functions.

### 1.8 HTTP/HTTPS server

| Item | State | Lives in | Deps / profiles | GPK-2 |
|---|---|---|---|---|
| HTTPS listener: `http/listen respond respond-with method path query body header content-type stop`; synchronous dispatch, serialised handlers | implemented, supported (G1–G3A) | C host module `glon_http.c` + CivetWeb 1.16 (vendored) + Glon `http.glon` | OpenSSL 3, pthreads; every profile (the G3 application needs constrained-notask or larger for its loader) | yes (`http`) |
| Asynchronous / task-mode responses (HTTP-H3E) | **experimental**, Worlds line | `vps/glon-http-h3e` | | **no** |

### 1.9 SQLite, security, cooperative tasks, Intent/View, graphics, games

| Item | State | Lives in | Deps / profiles | GPK-2 | Code cells |
|---|---|---|---|---|---|
| Cooperative tasks (`spawn yield run-tasks task-wait task-cancel …`) | implemented, supported | Glon library `modules/task.glon` + M1 core | TASKS ≥ 1; code: not in 64K or large | yes (`task`) | 2,276 [M] |
| SQLite (`sqlite/open prepare bind-* step reset finalize exec close`; queued async requests, opaque handles) | **implemented on the Worlds line, not integrated** | C host module `glon_sqlite.c` + `modules/sqlite.glon` (c2p, http-h3e, host-1c) | libsqlite3 (GPK-1 R0 pinned tree) | **no** | not measured here |
| Security primitives (`sec/random sha256 scrypt ct-eq time`) | **implemented on the Worlds line, not integrated** | C `glon_sec.c` + `modules/sec.glon` | OpenSSL | **no** | not measured here |
| Preview, media | **experimental** | `glon_preview.c`, `glon_media.c` (host-1c) | | **no** | |
| Intent (declarative native GUI) on Glon/View | **implemented on Linux (GV-1 M1–M3), separate build** | `view/` (View core, SDL2 + Cairo backend, headless backend; `view/glon/intent*.glon`); Win32 probe compile-checked only | SDL2, cairo, pango, libjpeg (pkg-config); built by `view/Makefile` with the desktop profiles | **no** (C7) | not measured in GPK-2 terms (V3: 1,034 code free with the full Intent stack on desktop-1m/4m [M]) |
| WASM modules (standalone, shop, live, kaka) | implemented, validated (11/11) | targets | emsdk 6.0.9; 64K map | yes (targets) | 2,981 free [M] |
| Kaka game | browser module **implemented**; native test harnesses only | `demos/kaka` | 64K without tasks | yes (wasm-kaka) | |
| Native games (Game Kit, raylib host, Doom G5a, GVA) | **experimental / parked** | own branches and hosts, pre-C1 64K | raylib, etc. | **no** | |

## 2. The smallest viable HTTPS client

**What exists:**
- the vendored CivetWeb already compiled into `http` builds has a client
  API: `mg_connect_client_secure` (host, port, optional server/CA
  certificate, SNI host name), `mg_get_response`, `mg_read` and
  `mg_printf` [S];
- `glon_http.c` uses only the server side [S].

**Proposal:** a host module `net` (`MODULES=net`) with a Glon library
`net.glon`, in the pattern of `file`:
- **Protocol:** one outstanding asynchronous request; success and failure
  closures run at the next host pump (as io and SQLite do); no new
  scheduler.
- **Vocabulary (to review):** `net/get url max-bytes on-ok on-fail`, and
  optionally `net/post url content-type body …`. The reply is
  `[status headers body]`, with the body as a `STRING!` up to `max-bytes`.
  Errors are `SIN! 'net …`: `'refused 'tls 'timeout 'too-large 'redirect
  'denied`.
- **Authority**, like files: denied unless granted, for example
  `--allow-net-connect HOST[,HOST]`.
- **TLS:** verify the peer by default, with `--ca-file`. Linux uses the
  system bundle; Windows and macOS need a pinned bundle, to be decided.
- **Simplifications:** no redirects (3xx is reported, not followed); a
  bounded timeout; HTTP/1.1; no keep-alive.
- **Cost:**
  - Glon side: functions only, so about 0 code cells (as `file` and
    `http`), plus strings-ext (504, often loaded already) [A];
  - C side: binary size only;
  - no new dependency, since it reuses CivetWeb and OpenSSL. A client-only
    build still links `civetweb.o`.
- **Risks:**
  - CivetWeb client calls block, so the request runs in the host pump with
    a hard timeout, and the Glon machine waits;
  - chunked responses and certificate checking must be verified;
  - Windows/macOS CA handling.

**Alternatives:**
- libcurl: a new dependency, and bigger;
- reusing Glon Fetch's brokered `curl`: desktop host only, and
  download-to-file only;
- none of the above.

The recommendation is CivetWeb, as a separately reviewed implementation
step with its own tests (local TLS server, size cap, timeout, denied host,
bad certificate).

## 3. Where Glon Standard can fit (estimates, to measure with config-check)

The sums use catalogue costs. "Text set" is case, block, list,
strings-text and numbers (≈424) [M]; string PARSE is not measured.

| Standard contents | Code cells needed beyond core | 64K (2,194 free) | desktop-*/server (3,164) | server-https (6,236) |
|---|---|---|---|---|
| file + text set | 504 + 424 = 928 | ≈1,266 free ✓ (loader tight) | ≈2,236 ✓ | ≈5,308 ✓ |
| + loop | +778 = 1,706 | ≈488 ✓ (tight) | ≈1,458 ✓ | ≈4,530 ✓ |
| + json | +1,214 = 2,920 | ✗ (−726) | ≈244 (tight, below the 256 warning) | ≈3,316 ✓ |
| + net client | +0 [A] | as above | as above | as above |
| + string PARSE | unmeasured | ? | ? | ? |

Code is not the only budget: the 64K loader (≈1.7 K cells left with the
text set) and the 256 globals will bind first for real scripts [M/A].

## 4. Proposed distribution definitions (for review)

Memory stays a separate choice everywhere. Each distribution names a
**default** profile that has been validated for it, and Custom changes it.
Nothing below is built yet. Items marked *(to integrate)* need their own
reviewed step.

| Distribution | Contents | Default profile | State |
|---|---|---|---|
| **Minimal** | core language, prelude, binding, strings | constrained (64K) | ready (as now) |
| **Standard**, general-purpose scripting | core + **text set** (strings-ext, strings-text, list, case, numbers, block) + **file** (+ atomic writes) + **loop** + **json**; **string PARSE** *(to integrate: promote the Stage-1 library and measure it)*; **HTTPS client** *(to integrate: `net`, section 2)*. **No HTTP server.** | A profile with ≥17,408 code cells. desktop-1m fits json only tightly (≈244 free, estimate), and server-https comfortably (≈3,300). Candidates: (a) server-https as validated; (b) a new general-purpose profile, a separate approved scaling decision. | needs integration and validation (text-set libraries staged into glon-lib and catalogued; loop provisional) |
| **Services** | Standard + **HTTPS server** (`http`) + web; optionally task + loop where code allows | server (validated with file + http); server-https for task + loop | ready for file + http; the rest by validation |
| **Worlds** | the Worlds development runtime, as now (file, http, task, loop, json, web, -O2). The **complete W5.7** adds SQLite, sec and task-mode HTTP *(to integrate from the Worlds line)*. | server-https | ready (development runtime); complete W5.7 not integrated |
| **Intent** | the Glon/View host with the Intent libraries (SDL2/Cairo/pango/libjpeg) as a host capability, plus the Standard text set | chosen separately; View is currently built and verified with the desktop profiles, which is an observation, not a requirement | implemented on Linux in `view/`; **not integrated** into GPK-2 (C7) |
| **Games** | none yet; the Kaka browser module stays under WASM | | not integrated (native game hosts are parked on their branches) |
| **WASM** | standalone, shop, live, kaka, as now; candidate: the PARSE playground module once it is validated | 64K (fixed by target) | ready |

## 5. Recommended next steps, in order (each separately reviewable)

1. **Catalogue what already exists and is tested.** Add `strings-text`,
   `list`, `case`, `numbers`, `block`, `file-atomic` and block `parse` as
   `config/libraries` entries, with costs re-measured by `config-check`.
   Stage them into `glon-lib/` as an option.
   - Effect: no runtime change; Standard becomes definable.
   - Open point: the `s/find` name collision noted in GLON-VIEW-CORE-V1
     (C2 `find.glon` vs `strings-text`) must stay resolved.
2. **Measure** Standard's candidate sets on desktop-1m, server and
   server-https, for code, loader, globals, symbols and sites. Then decide
   the default profile, or propose a general-purpose profile (an approved
   scaling decision).
3. **Promote string PARSE:**
   - move the Stage-1 `parse.glon` from the playground into a library;
   - test it in the CLI;
   - measure it.
4. **HTTPS client (`net`):** a design review, then an implementation with
   TLS, timeout, size-cap and authority tests on the Linux runner (section 2).
5. **Then redefine the presets and distributions** (Standard without a
   server, Services with one), keeping the menu flow as built.

## 6. Questions for review

1. Should Standard's default memory profile be server-https (validated
   today), or should a general-purpose profile be proposed?
2. Should the HTTPS client be CivetWeb-based (recommended), libcurl, or
   deferred?
3. Should string PARSE (Stage 1) become part of Standard, or stay optional?
4. Should Standard include `json` by default, given its 1,214 code cells?
