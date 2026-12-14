# GLON-RUNTIME-RESOURCE-AUDIT-01 — code space, allocator, privileged operations

Status: **design and measurement only.** No runtime, library or profile
change was made. Frozen S1 (`s1.c`, `s1.h`, `tests.c`, `adversarial.c`,
`claims.c`) was not modified. The measurements used temporary scratch copies.
DeepSeek's Firebird work and the live classroom were not touched.

Date: 2026-12-14. Author: Claude (Opus 5.5).

**Source measured:** `io-hardening/01` 58b17fd2 (GLON-BUFFER-02). Its
`r0_s1_runtime.c` and `r0_s1.h` are byte-identical to those on
`acct-r/runtime` f90d85b1, so the allocator and code-space findings apply to
the canonical runtime base as well.

Inputs: `glon/engineering-memory/buffer-02-deepseek-acceptance.md` and
`investigation-post-gc-same-size-alloc.md`.

Tags: **[M]** measured here, **[C]** read from the code, **[E]** estimate,
**[R]** recalled REBOL precedent that is not yet checked against the original
documentation.

---

## Summary

| Question | Finding |
|---|---|
| What uses code space? | The runtime's own emitted code is **12,945 cells** on every large profile (12,891 on constrained) [M]. After that, only `masm`/`raw` blocks use code space [M][C]. `func` definitions and the C host modules (`http`, `sec`, `sqlite`, `file`) use none [M]. |
| Why 18,176 on general? | `CODE_CAP` 18,432 minus the frozen 256-cell data-stack reserve. Code starts at cell 256. Above it, the main return stack runs to the **frozen `RS_INIT` = 24,576** [C]. |
| Does unused vocabulary occupy code? | **Yes for `masm`:** a library's `masm` words are assembled when the library loads, whether or not they are ever called. **No** for `func` words and C natives [M][C]. |
| Can a larger server profile fix it? | **Only a little.** `server-https` (`CODE_CAP` 20,480) is already at the ceiling the frozen map allows: 24,576 − `R0S1_RS_MIN` 4,096 = 20,480 [C]. Beyond that, code must shrink or move to a second code area. |
| Post-collection slowdown: root cause | **Confirmed by counting.** With a large live object in the heap, a collection leaves a free hole smaller than the next request below the frontier. Every same-size allocation then passes it, so the GLON-MEM-3 hint never advances. 65,536 allocations visited **236 million blocks** and took **25.2 s**; mixed sizes visited 116,822 and took **1.45 s** [M]. |
| Recoverable allocation failure | Not today: genuine out-of-memory is `HOST_DUMP; HALT` [C]. A raise is feasible: only 5 runtime call sites and 11 library `CALL alloc` sites allocate, and task worlds already raise `'machine 'stack-exhausted` [C]. |
| Is privileged vocabulary enforced? | **No, purely conventional.** Any loaded source file may define `masm` and read or write any memory cell; my measurement program did exactly that [M]. Library-internal `raw-*` words are ordinary globals that any program can call [M]. Network data never becomes source, so the exposure is limited to the application's own files [C]. |

---

## 1. Code space

### 1.1 Memory map (general profile) [C]

| Region | Cells | Notes |
|---|---|---|
| code | 256 – 18,176 | `R0S1_CODE_LIMIT` = `CODE_CAP` − `R0S1_DS_RESERVE` (256) |
| data-stack reserve | 18,176 – 18,432 | the main data stack grows down from `DS_INIT` = `CODE_CAP` |
| main return stack | 18,432 – 24,576 | 6,144 cells; `RS_INIT` 24,576 is **frozen** (`s1.c`, `r0_s1_layout.h` static assert) |
| fixed runtime state | 24,576 – 32,768 | `HEAP_BASE` 32,768 is frozen |

Code and the main return stack share the fixed window below 24,576. More
code means fewer recursion levels. `r0_s1_layout.h` requires at least
`R0S1_RS_MIN` = 4,096 return-stack cells, which caps `CODE_CAP` at **20,480**:
the value `server-https` already uses.

General's 6,144-cell return stack gives 62 recursion levels on the
`lim/sum` test (GPK-2-STANDARD-PROFILE). At 4,096 cells that would be about
41 [E].

### 1.2 Runtime code: 12,945 cells [M]

Measured with the GPK-2 budget probe built with `-DR0S1_GC_PROF`; the rows below sum to exactly 12,945. Its
`GCPROF_EMIT` markers only read `asm_here()` and emit nothing, and the total
matched the plain probe exactly.

| Part | Cells | | Part | Cells |
|---|---:|---|---|---:|
| collector (`collect` incl. roots 1,014, drain 250, sweep 225) | 1,489 | | `native` dispatch | 1,804 |
| `mark_value` | 839 | | `subexpr` | 919 |
| other mark/trace/scan | 1,356 | | `invoke_closure` | 849 |
| `alloc` | 391 | | `mkclosure` | 558 |
| error core (raise, judge, landing) | 400 | | `set` / `lookup` / `reduce_block` | 407 / 397 / 396 |
| escape-law checks (`esc_*`, 7 routines) | 726 | | `invoke_raw` / `return` / `values` | 331 / 322 / 260 |
| lexer, hash index, `mkctx` | 673 | | `run_block` / `append` / `binding_ctx` / `block_eval` / `reduce` / `main` | 209 / 197 / 171 / 116 / 113 / 22 |

**Where the cells go** [M]. The frozen S1 macro-instructions are large:
- `EXIT` is 17 cells, emitted 74 times;
- `CALL` is 21 cells, emitted 82 times;
- `>R` is 14 cells, emitted 70 times;
- `R>` is 14 cells, emitted 28 times.

Together that is **4,352 cells, 34 % of the runtime.**

### 1.3 Library code [M]

Measured on general with the budget probe. A static per-word sizer
(`masm_sizes.py`, which follows `raw_size()`) agrees with the probe to the
cell for every file.

| Library (path loaded by glon) | Code cells | Largest words |
|---|---:|---|
| `prelude` | 416 | `mk-string` 155, `s/raw-eq` 116 |
| `binding` | 67 | `set` 67 |
| `strings` | 304 | `raw-cat` 203 |
| `strings-ext` | 504 | `raw-scan-set` 261, `raw-slice` 168 |
| `loop` | 778 | `loop/range` 259, `loop/while` 220, `loop/repeat` 170 |
| `task` | 2,276 | `tasks/run-loop` 309, `task-wait` 183 |
| `json` | 1,214 | `j/raw-utf8?` 521, `j/raw-escape` 437 |
| `buf` | 1,466 | `buf/raw-write` 623, `buf/raw-open` 587, `buf/raw-make` 158 |
| `buf-hex` | 500 | `buf/raw-unhex` 276, `buf/raw-hex` 224 |
| `bin`, `tcp`, `net`, `list`, `block`, `parse`, `string-parse`, `strings-text` | 31 – 170 each | |
| `http`, `sec`, `sqlite`, `file`, `file-stream`, `file-atomic`, `web`, `case`, `numbers` | **0** | ordinary `func` over C natives |

Across all 17 libraries with code (8,278 cells) [M]:

| Instruction | Share |
|---|---:|
| `LIT` operands | 36.9 % |
| plain ops | 31.3 % |
| `EXIT` (79 × 17) | 16.2 % |
| `CALL` (22 × 21) | 5.6 % |
| branches | 7.8 % |

### 1.4 The Firebird-style stack [M]

Loaded in order: prelude, binding, strings, strings-ext, loop, tcp, bin, buf,
buf-hex, json.

| Profile | Free after `buf` | `buf-hex` | `json` |
|---|---:|---|---|
| general | 1,354 | fits, 854 left | does not fit |
| server | 330 | does not fit | — |
| server-https | 3,402 | fits | fits, 1,688 left |

DeepSeek's driver uses the rest. Their measurement, with both benchmark
libraries, was 41 cells free on general.

### 1.5 Options to reduce code space, ranked

| Option | Saves | Speed cost | Touches | Notes |
|---|---:|---|---|---|
| **A. Shared `EXIT` in `masm`:** the masm assembler emits `BRANCH r_exit` (5 cells) for `EXIT`. `r_exit` is one frozen `asm_exit()` in the runtime. | 79 × 12 = **948** in the measured libraries | one extra `BRANCH` (3 S1 instructions) per masm return | `r0_s1_runtime.c` assembler only | `EXIT` depends only on the return stack, not on where it is. `raw_size()` must change with it. |
| **B. Shared `CALL` trampoline in `masm`:** `LIT cont LIT callee BRANCH r_call` (9 cells). | 22 × 12 = **264** | about 3 instructions per call | assembler | The continuation is per site, so it is passed as a literal. |
| **C. The same for cold runtime routines:** error paths, `esc_*` checks, mark/trace subroutines; not the evaluator hot path. | up to about 1,500 of the runtime's 4,352 [E] | none on hot paths, if chosen well | runtime emitters | Needs per-routine selection and the FIB/benchmark gates. |
| **D. Split rarely used vocabulary into separate libraries,** as `buf-hex` was split from `buf`. Candidates: `json` (decode vs encode), `loop/range`, `task`. | up to the size of the split | none | libraries | The cheapest structural lever. |
| **E. Second code area:** assemble `masm` into a profile region above `HEAP_BASE`. Frozen S1 executes code anywhere in `M`, because `IP` is just a cell [C]. Frozen `s1.c` keeps its emission cursor `here` private, with no setter [C], so the runtime would need its own writer using the frozen `OP_*` encodings. It would check that writer cell for cell against `s1.c`'s sequences at start-up. | removes the 20,480 ceiling for libraries | none | runtime, profiles | The largest change. It frees library code from the return-stack trade-off. |
| **F. Larger profile.** | at most +2,048 over general (`server-https`) | none | profiles | Already the ceiling (§1.1). It costs recursion depth. |

**Recommendation:**
- **Now:** D, the library splits, as an ordinary library change. A and B
  together recover about 1,200 cells across the measured libraries for about
  30 lines of assembler.
- **Later:** E is the real fix for "more libraries". It should be a separate
  design with an owner decision.
- **No new server profile:** a larger profile can't exceed 20,480.
- **Benchmark C before any change,** because the runtime's `EXIT`s include
  the evaluator's hot returns.

---

## 2. Allocator

### 2.1 Root cause of the post-collection same-size slowdown — confirmed [M]

**Method:**
- A scratch build of the runtime with four counters in free fixed-state cells
  24,685–24,690, inside the gap `r0_s1.h` documents for profiler counters
  (`alloc-scan-counters.patch`). The counters record:
  - blocks visited by the first-fit scan;
  - free blocks passed that were too small, with the last one's size;
  - bumps;
  - reuses.
- Read from the test program with a two-word `masm` reader (`rd.glon`).
- `-O2`, general profile, `MODULES=file,loop`.

**Results:**

| Program | Allocations | Collections | Blocks visited | Small free blocks passed | Time |
|---|---:|---:|---:|---:|---:|
| 66-byte slices of a 100-byte literal | 65,536 | 6 | 54,633 | 0 | 1.68 s |
| same, after building a **65,536-byte live string by doubling** | 16,384 | 1 | 18,976,563 | 6,158 | 2.00 s |
| | 32,768 | 3 | 93,254,821 | 21,172 | 9.50 s |
| | 65,536 | 6 | **236,419,943** | 51,885 | **25.20 s** |
| same with a 1-byte slice in each iteration | 65,536 + 65,536 | 8 | 116,822 | 17 | **1.45 s** |

**Mechanism** (GLON-MEM-3 hint rule in `emit_alloc`) [M][C]:
1. A live large object, the doubled string, sits in the heap. After a
   collection, the free space is the run below it and the run above it.
2. 96-cell requests split the lower run until its remainder is too small. The
   counter shows the remainder that is passed is **48 cells**: at least the
   32-cell split threshold, so it is split off as a free block, but smaller
   than 96.
3. Each later request starts at the hint, passes that 48-cell block (`T8 = 0`),
   and walks every block allocated since then before it finds space. Because a
   free block was passed, the hint is not moved, so the next request repeats
   the walk. That costs O(n) per allocation and O(n²) per collection cycle.
4. Mixed sizes fill the 48-cell block with a 1-byte string, which is a
   32-cell request, so the hint advances again.

The recorded hypothesis was right about the mechanism. Its first suggested
fix, skipping holes smaller than the minimum extent, would **not** fix this
case, because 48 cells can still hold a minimum-size object.

**Why my first reproduction showed no slowdown:** with only small objects
live, every collection merges the heap into one free run (`free_blocks=1`), so
no hole is left behind.

### 2.2 Correction options (design only)

| Option | Effect on the measured case | Cost |
|---|---|---|
| **Size-class hints** (recommended): 3–4 hints, for example for extents ≤ 32, ≤ 64, ≤ 128 and larger. Each is a lower bound for free blocks of at least its class minimum. A scan for class *c* starts at its hint and advances it when no free block of at least that size was passed. The sweep resets every hint to its first suitable free run, or conservatively to the first free run. | 65,536 case should approach the mixed-size cost, about 1.5 s [E] | 3–4 fixed-state cells; about 100–150 code cells in `alloc` and `sweep` [E] |
| Hint skips holes below the *request's* size and keeps a separate "lowest free" bound for small requests | the same, for two sizes | less code; degrades with three or more interleaved sizes |
| Next-fit (roving pointer) | O(1) average | worse fragmentation; risks the fail-stop of §2.3 sooner |
| Compaction | removes holes | moving collector; out of scope |

**Acceptance for any change:** the GLON-MEM benchmarks, the fragmentation
fail-stop tests (`issue-managed-heap-fragmentation-failstop.md`), these four
reproducers, and the FIB/traffic benchmarks for evaluator regressions.

### 2.3 Recoverable allocation failure and aggregate limits [C]

**Today:**
- **Out of memory after one collection:** `emit_alloc` ends in
  `HOST_DUMP; HALT`. It halts the whole process, every client of a server
  included.
- **Other resource fail-stops in the main world:**
  - `GC_WORKLIST_FULL`;
  - `CONTEXT_FULL`;
  - data- and return-stack exhaustion. Task worlds already turn these into a
    `'machine 'stack-exhausted` SIN!.
- **Integrity fail-stops:** the other 22 of the runtime's 29 fail-stop sites
  are corruption checks: out-of-range pointers, corrupt counts, a non-closure
  invoked, and similar. They **must stay fatal**.

**Why a raise is feasible:**
- Only **5** runtime sites call `r_alloc`, plus **11** `CALL alloc` sites in
  the measured libraries. That is small enough to audit for multi-step
  allocations that could leave half-built structures reachable.
- The safepoint law already requires the data stack to hold only tagged
  values at allocation, and a raise unwinds SP and RP to the judge frame.
- `raise3` builds the SIN! by allocating, so it needs memory exactly when
  none is left.

**Proposed design, not implemented:**
1. **Impossible requests:** if an extent is larger than the whole managed
   heap or a per-object maximum, raise `'machine 'alloc-too-large` before
   collecting. There's no state hazard, because nothing has been allocated or
   collected. This is the general form of the SQLite reply cap.
2. **An emergency reserve:** the allocator's limit sits a few hundred cells
   below `GC_HEAP_LIMIT`. On a real failure the reserve is opened for one
   raise of `'machine 'memory-exhausted`. Once the judge has unwound, the
   failed request's objects are unreachable, so the next collection restores
   the reserve.
3. **Only where a judge exists:** in the main world without a judge it stays
   a fail-stop, as today. The HTTP bridge already runs each request under a
   containment boundary, so a server fails only that request.
4. **Per-request aggregate budget:** an optional cell budget per host turn
   counts allocated extents, `PF_ALLOC_CELLS`-style, in a non-profile cell.
   It raises `'machine 'budget` before allocating. This addresses the
   aggregate retention measured in BUFFER-02: 15 × 64 KiB buffers, or 5
   frozen-plus-hex pairs, fail-stop. It is the REBOL 3 `secure [memory …]`
   quota idea, set by the host, not the program.
5. **Telemetry:** report heap occupancy and the largest free block per turn
   (`--gc-report` already computes `free_blocks` and `free_cells`), so
   services can see their margin.

**Audit needed before implementing:** each of the 16 allocation sites must
leave no partly initialised object reachable if a raise happens at that
allocation.

---

## 3. Privileged operations

### 3.1 Enforcement today: none [M][C]

- **Any source file can use `masm`:** the parser accepts `masm`/`raw` blocks
  from every source given to `glon`, with no flag, phase or capability
  check. A `grep` of the runtime and CLI for any gate finds none.
- **Shown by this audit's own tools:** `rd.glon`, an ordinary program file,
  defines `masm` words that read any cell (`ap/rd`) and write fixed-state
  cells (`ap/zero`).
- **Library internals are callable:** `s/raw-eq`, defined inside the
  prelude's `do [ ]` group as an "internal helper", is an ordinary global. A
  program called it successfully. The same holds for `buf/raw-open` and
  `buf/raw-write` (DeepSeek's caveat 1).
- **BUFFER-02's guarantees are guarantees of the public API only.** Any
  `masm`, from a library or an application, can forge a GC header.
- **Network data never becomes code:**
  - with the source bridge, the host encodes request bytes as integers in
    `mk-string [ … ]`;
  - the native bridge builds values directly.

  The only way to reach `masm` is the application's own source files.

### 3.2 Proposed trusted-library boundary (design only)

| Layer | Mechanism | Closes |
|---|---|---|
| **1. Load-phase seal** (recommended first) | `glon` loads its libraries (exe-dir `glon-lib/`, the selected modules), then sets a runtime "masm sealed" flag before the first application file. The parser then refuses `masm`/`raw` blocks with a new parse outcome such as `privileged`. `--allow-masm` reopens it for benchmarks, tests and library development. | arbitrary memory access from application source |
| **2. Privileged-word list** | Libraries declare their `raw-*` words in a manifest or `VOCABULARY.json`. Each symbol gets a privileged bit. Once sealed, the parser refuses application source that names a privileged word, and the computed `get`/`set` (`binding.glon`) refuse privileged symbols. | calling `buf/raw-open`, `s/raw-eq` and similar from application code |
| **3. Module contexts** (later) | Library-private contexts with explicit exports, after REBOL 3 modules and `protect/hide` | the naming convention altogether |

Layers 1 and 2 are small runtime and CLI changes, a flag and a symbol bit,
with no frozen S1 effect. Layer 3 is an evaluator-level design.

**Precedent [R]:** REBOL/Command and REBOL/Pro gated `make routine!` (native
library calls) behind `secure` (`library` target). Red allows `routine!` only
in compiled code, never created by the interpreter at run time. Both
correspond to "machine-level definitions only from trusted, pre-sealed
sources".

**Departure:** Glon fixes the seal before the application runs, and the
program can't lift it, in line with catalogue §1. REBOL's `secure` could be
changed by the program unless `secure` itself was protected.

### 3.3 What stays conventional even with layers 1–2

- **Libraries' own `masm` remains fully privileged.** Code review and the
  BUFFER-02-style adversarial suites stay the control.
- **`--allow-masm` builds** (tests, benchmarks) remain unrestricted, so
  servers should never run with it. The deploy procedure can assert this.

---

## 4. Decisions requested

1. **Code space:** approve library splits (D) and a shared `EXIT`/`CALL` in
   the masm assembler (A+B) for a measured prototype. Defer the second code
   area (E) to its own design. No new server profile.
2. **Allocator:** approve a prototype of size-class hints on a separate
   branch, with the acceptance tests listed in §2.2.
3. **Allocation failure:** approve the 16-site atomicity audit, then
   prototype `alloc-too-large` and the emergency-reserve raise, judge-only.
4. **Privilege:** approve the load-phase seal (layer 1) and the
   privileged-word list (layer 2) as the trusted-library boundary.

## 5. REBOL precedent

| Area | REBOL | Glon finding |
|---|---|---|
| Memory quotas | R3 `secure` targets include `memory` and quota forms such as `secure [eval 50000]` (catalogue §1, verified) | per-request budget set by the host, §2.3 item 4 |
| Machine-level definitions | `make routine!` gated by `secure` [R]; Red `routine!` compile-only [R] | load-phase seal, §3.2 |
| Hiding internals | R3 `protect/hide`, modules with exports (catalogue §2, verified for `protect`) | layer 3, later |
| Series and binary | catalogue §13 | unchanged; BUFFER-02 |
| Collector | REBOL `recycle`, `stats` [R] | telemetry, §2.3 item 5 |

## 6. Reproduction

Tools are in `experiments/glon-runtime-resource-audit-01/`:
- `budget-probe-emit-breakdown.patch` with `-DR0S1_GC_PROF`. Also wrap the
  seven `emit_esc_*` calls in `GCPROF_EMIT`, using the `sed` in the README.
- `masm_sizes.py` (static per-word sizes).
- `alloc-scan-counters.patch`, `rd.glon` and `mk.sh` (allocator counters and
  reproducers).

The README gives the exact commands. All builds were scratch copies of
58b17fd2.
