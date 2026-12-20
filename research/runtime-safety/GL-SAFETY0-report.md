# GL-SAFETY0 — Runtime Safety and Baseline Reconciliation

**Task:** GL-SAFETY0  
**Date:** 2026-12-20  
**Research branch:** `research/glon-runtime-safety`  
**Worktree:** `/var/tmp/glon-safety0`  
**Authoritative runtime branch:** `origin/development/glon-worlds-w5.10` at
`f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26`  
**Latest runtime source commit:** `dd235b2b5811058b9660dcab3d4f23f0b56cf344`
("Runtime/docs: clarify LOOKUP value and address modes", 2026-12-03)  
**Status:** investigation and reproductions only. No implementation fix, no
change to frozen S1, no eighth primitive, no deployment, no application-data
change, and no interaction with the formal-verification research branch.

---

## 1. Executive Summary

1. **The current authoritative Glon runtime development baseline is
   `development/glon-worlds-w5.10` at
   `f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26`** (2026-12-04, merge of PR #15).
   Its runtime source is unchanged since the latest runtime commit
   `dd235b2b5811058b9660dcab3d4f23f0b56cf344` (2026-12-03). `origin/main`
   (`2238e87f`, 2026-12-07) is not the runtime development branch.

2. **`main` is effectively a GitHub Pages publication branch carrying a stale
   source snapshot.** `main` and the development branch diverged at
   `7492dcd226b9c02824066a88be170911684ec4a3` (2026-09-19). All 140
   post-divergence commits on `main` touch only `docs/`; `git diff 7492dcd
   origin/main -- . ':!docs'` is empty. `main`'s runtime source last changed at
   `bf1edeb9` (2026-09-19), while `docs/language/*` was copied into `main` on
   2026-11-17 by `5e6864c` from a newer published documentation state. That is
   why `main` at `2238e87f` contains laws and specifications (`SIN!`,
   `raise`/`judge`, strings, newer tests, 922-check audit) that its old runtime
   source does not implement.

3. **The authoritative runtime retains the frozen S1 substrate unchanged.**
   `s1.c`, `s1.h`, `tests.c`, `adversarial.c` and `claims.c` at
   `f9a4bb1` are byte-identical to tag `s1-frozen-v1`
   (`f90496c26dc45c7a387d8fc8639cd2781507d3d2`), and
   `bash check-frozen-s1.sh` passes on `research/glon-runtime-safety`.

4. **Several GL-FV0-DS safety defects are refuted/mitigated on the current
   runtime, but the core arithmetic policy defect is confirmed:**
   - **Refuted for the loader:** current `r0_s1_runtime.c` checks every
     `lalloc()` return; loader exhaustion is a clean
     `RESOURCE_ERROR / loader_exhausted` with rollback. An ASan/UBSan probe
     reported no invalid write and restored `GC_LOADER_HP`.
   - **Mitigated above S1 for ordinary Glon stack/heap exhaustion:** main-world
     return-stack exhaustion and managed-heap OOM end in a clean, unjudgeable
     `halted (no SIN!...)` exit-1 fail-stop, not a crash or silent corruption;
     M1 task stack exhaustion is a catchable `SIN! [machine stack-exhausted 5]`
     (verified with a task-enabled build).
   - **Confirmed arithmetic defects:** ordinary Glon `/` by zero kills the
     process with `SIGFPE`; `+`, `-`, `*` silently wrap at the tagged integer
     boundaries (`max+1 -> min`, `min-1 -> max`, `max*2 -> -2`); `0 - min`
     and `min / -1` silently wrap to `min`; malformed operands (`NONE`,
     `WORD`, `STRING!`, `BLOCK!`) are untagged by `/16` and treated as integers;
     `judge` does not catch any of these. Existing `SIN!`/`raise`/`judge`
     machinery works for errors that are actually raised, but core arithmetic
     never raises one.
   - **Confirmed unchecked helper defect:** prelude `block-at` and `block-len`
     are unchecked raw `masm` helpers; out-of-range/malformed operands read
     arbitrary memory (`block-at [1 2] 100000` -> `SIGSEGV`; `block-len "abc"`
     returns `3`). This is separate from the explicitly trusted `raw`/`masm`
     trapdoor and is fixable above S1.
   - **Raw S1 hazards remain:** `raw`/`masm` can still read/write arbitrary
     memory, call raw `HOST_ALLOC` without heap limits, perform raw
     `DIV`/`MOD` by zero, and push between stack-guard steps. These are
     properties of frozen S1/the RAW trapdoor and cannot be fully removed
     above S1 without restricting/removing RAW or changing frozen S1.

5. **Native/WASM parity could not be executed for the current runtime:** no
   `emcc`/`clang`/`wasm-ld` is installed here. The tracked `.wasm` artifacts are
   stale (oldest from 2026-09-16/17; the newest tracked `glon.wasm` is from
   2026-11-12, before the Dec 3 runtime); `standalone/node_test.js` fails
   against the stale committed `standalone/glon.wasm`, as the repository's own
   ABI document notes. Source inspection identifies real native/WASM
   behavioural divergence: 64-bit vs 32-bit `intptr_t`/tagged range
   (±2^59 vs ±2^27), native `-fwrapv` vs no `-fwrapv` in WASM flags, native
   `SIGFPE` vs WASM trap on divide/modulo by zero and raw `INT_MIN/-1`, and
   64-bit Linux `long` vs 32-bit WASM/Windows `long` in frozen S1's `%ld`
   print path. Current WASM behaviour is therefore **not reproduced**, only
   source-analysed; a pinned Emscripten rebuild is needed (the Issue #10
   acceptance record reports Emscripten 3.1.69 works; 7.0.1 does not link the
   standalone target).

6. **The intended policy—ordinary Glon arithmetic traps overflow and division
   by zero with structured, catchable errors—is not implemented.** The
   runtime's current `-fwrapv` provides implicit two's-complement wraparound,
   not trapping and not an explicit wrapping API. This is fixable entirely in
   the emitted S1 evaluator above frozen S1 (type/tag checks, bounds checks
   before/after host operations, existing `SIN!` machinery), without an eighth
   primitive. The report proposes a staged remediation sequence and explicitly
   separates above-S1 fixes from frozen-S1/RAW-trust limitations.

---

## 2. Authoritative Runtime Baseline and Commit

### 2.1 Identifying the current runtime development branch

I inspected local refs, `git ls-remote --heads origin`, and histories touching
`r0_s1_runtime.c`, `r0_s1.h`, `r0_s1_layout.h`, `s1.c` and `s1.h`. Findings:

| Ref | Tip commit / date | Runtime source status |
|---|---|---|
| `origin/development/glon-worlds-w5.10` | `f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26` (2026-12-04), PR #15 merge | **Authoritative runtime development branch.** Runtime files match `dd235b2` (2026-12-03), the newest runtime commit in the repository. Includes PR #14 (Issue #10 unbound-word `SIN!`) and PR #15 (native CI repair). |
| `origin/fix/issue10-native-ci` | `966558f95bb299d8ba33af2ba28aea6b8324d55d` | Feature branch merged into `development/glon-worlds-w5.10` by PR #15. |
| `origin/pr/issue10-unbound` | `b6d1c8c6c3cae971f494435b9203114302402265` | Feature branch merged by PR #14; not the integration baseline. |
| `origin/main` | `2238e87f1a9fdf687ff07a6a67e46b7090467a4b` (2026-12-07) | Stale publication branch; runtime last changed `bf1edeb9` (2026-09-19); no `SIN!` implementation. |
| `integration/glon-languages` | `717a330` (2026-12-12) | Runtime from `aaf2bf8` (2026-12-02), includes `SIN!`/strings/GC but **lacks** Dec 3 `5d5890d`/`dd235b2` unbound-word changes. Application integration branch, not runtime baseline. |
| `mandarin-release-01` (local checkout, also in main repo) | `f2026fd8b213f6539cc92ed27872bc76951c1779` (2026-12-20) | Same older runtime base `bde673c` as `integration/glon-languages`; application/content branch. |
| `origin/design/gpk-2-acct-r` | `2dfbd9b` (2026-12-17) | Same older runtime base `bde673c`; account/pilot integration branch. |

The latest commit touching the runtime files is:

- `dd235b2b5811058b9660dcab3d4f23f0b56cf344` — 2026-12-03 03:39:21 +0000 —
  `Runtime/docs: clarify LOOKUP value and address modes`;
- its parents include `5d5890d` — `Runtime: raise unbound-word SIN! on value
  lookup misses`.

`git diff --stat dd235b2 f9a4bb1 -- s1.c s1.h r0_s1_runtime.c r0_s1.h
r0_s1_layout.h m1_layout.h` is empty, confirming the branch tip has the latest
runtime source.

**Documentation naming lag:** `README.md` and `BUILD.md` on this branch still
say the current W5.9 source branch is
`development/glon-worlds-k2-integration`, but that branch does not exist in
local refs or `git ls-remote --heads origin`. The Issue #10 records
(`ISSUE-10-NATIVE-CI-REPAIR.md`, `ISSUE-10-FINAL-ACCEPTANCE.md`) and the actual
branch history identify `development/glon-worlds-w5.10` as the active W5.10
branch. This stale README naming is a documentation issue, not a reason to use
an older branch.

### 2.2 Research worktree

- New worktree created at `/var/tmp/glon-safety0` on branch
  `research/glon-runtime-safety` from
  `origin/development/glon-worlds-w5.10` (`f9a4bb1`).
- The formal-verification worktree `/var/tmp/glon-fv0-ds` and branch
  `research/glon-formal-verification-ds` were not modified or used.
- The main repository checkout at `/home/graham/repos/glon-acct-r` remained on
  `mandarin-release-01` (`f2026fd`) and clean.

### 2.3 Frozen S1 verification on the current runtime

`bash check-frozen-s1.sh` on `research/glon-runtime-safety`:

```text
OK: S1 substrate frozen at f90496c26dc45c7a387d8fc8639cd2781507d3d2; all frozen files unchanged.
```

The five frozen blob IDs equal the `s1-frozen-v1` tag:

| File | Blob at `s1-frozen-v1` and current `f9a4bb1` |
|---|---|
| `s1.c` | `7a3a2709309f41ad1083c8ab20be8b7644f9f321` |
| `s1.h` | `1fa7017ffeb70388e4b7cc8ca9fec3dd70c22e38` |
| `tests.c` | `3d4a3b474e15b29e3c35308282bac62a1f289eef` |
| `adversarial.c` | `a328dced2aed4aab1888d60cfac7f27f0f8bb453` |
| `claims.c` | `2ebf2387356465b2f71af6fd133f5fa035892789` |

No eighth S1 primitive was added or proposed.

### 2.4 Current branch size and implementation status

On this baseline:

- `s1.c`: 195 lines; `s1.h`: 92 lines (frozen).
- `r0_s1_runtime.c`: **5,475 lines** (expanded from the 2,438-line main
  snapshot); `r0_s1.h`: 836 lines.
- `Makefile` native flags:
  `-std=c17 -fwrapv -Wall -Wextra -O0 -g` (line 2).
- `r0_s1.h` now defines `T_ERROR = 14` (`SIN!`), error native IDs 105–111 and
  runtime error registers; the current runtime implements `create-sin`, `sin?`,
  `sin-type`, `sin-id`, `sin-arg`, `raise`, `judge` and unbound-word `SIN!`.
- `make glon MODULES=` builds the constrained minimal CLI cleanly.
- `make glon MODULES=task MEM_PROFILE=server-https` builds the task-capable CLI
  cleanly and was used for the task-stack check.

**Existing test-suite observation:** `make s1` built all test objects and the
`s1` binary. Running `./s1` passed the suites through string operations
(including all R0-S1 tests, debugger, M1, M2, M3/M3B/M3C/M3D, P4, P5, lambda,
masm, GC, invoke, reduce, parse, equality, bound-block, CASE, escape law,
`SIN!`, primer, parse hardening, context capacity, session and string ops),
reaching 972 `ok:` lines, then remained CPU-bound at the traffic simulator
test 8 (`R0-S1 IDM traffic simulator ... ok: 7`, then `ok: 8` printed `[dump]`
and stalled). It was terminated after ~3.5 minutes. This matches the earlier
`docs/language/verification.md`/`spec.md` recorded traffic-test-8 discrepancy;
it is a test-suite limitation, not caused by this investigation.

---

## 3. Why `main` at `2238e87f` Has Documentation for Absent Runtime Features

### 3.1 Git divergence facts

- Merge base of `origin/main` and `origin/development/glon-worlds-w5.10`:
  `7492dcd226b9c02824066a88be170911684ec4a3` (2026-09-19,
  "Eliminate sequential dispatch in compiled-S1 execution").
- `main` has **140 commits** after that merge base, all of them under `docs/`.
  `git log --name-only 7492dcd..origin/main` contains 588 unique paths, all
  under `docs/`; `git diff --stat 7492dcd origin/main -- . ':!docs'` is empty.
- The last runtime commit on `main` is `bf1edeb9` (2026-09-19,
  "Measure the interpreted S1 layer via mechanical compilation").
- `docs/language/GLON-ALPHA-LAWS.md`, `spec.md`, `verification.md`, etc. were
  added to `main` by `5e6864ccb639594ef098d1cd5ff37da9455c8561` (2026-11-17,
  "Publish the Glon site (landing page and built demos) to docs/"), together
  with generated grammar/site files. That documentation describes a newer
  development state (including `SIN!`, `raise`, `judge`, managed strings,
  case/escape laws, and files/tests such as `r0_s1_error_tests.c` and
  `r0_s1_session.c`) that had been developed on the development line, while
  `main`'s runtime C source remained the September snapshot.
- `main`'s only substantive recent change `2238e87f` touches
  `docs/demos/kaka/kaka.html`, `docs/grammar/...pyc`, and
  `docs/shop/https.html`; it does not update any source file.
- `docs/` on `main` contains the built site, grammar pages, WASM/demo
  binaries, shop pages and published language docs, and README links the live
  GitHub Pages demo at `https://gchiu.github.io/rebol-substrate-experiment/`.
  There is no `.github` workflow directory in `main`'s tree; deployment
  history is represented by the repetitive `Publish the Glon site ... to docs/`
  publication commits and PR #12
  (`Merge pull request #12 from gchiu/docs/glon-worlds-w5.10-pages`).

**Conclusion:** `main` in this repository is primarily a GitHub Pages/docs
publication branch, not the runtime development line. It retains an old
source snapshot because development occurred on separate branches, while the
published docs under `docs/` were copied over from a newer documentation
state.

### 3.2 Secondary documentation divergence on the current development branch

Even on the authoritative `development/glon-worlds-w5.10` branch, root
normative documents and the published copies under `docs/language/` differ:

- Root `GLON-ALPHA-LAWS.md` is the authoritative contract per `AGENTS.md`;
  `docs/language/GLON-ALPHA-LAWS.md` and `docs/language/laws.md` are stale
  copies. `diff -u` currently shows 55 changed lines: the root copy has
  `GLON-VOCAB-1` vocabulary/assignment rules, the `unbound-word` `SIN!`, and
  the updated main-world/task stack-exhaustion distinction; the docs copy
  lacks these updates.
- `docs/language/spec.md` is partly current (it now describes arithmetic
  overflow/division as `UNRESOLVED`, main vs task stack behaviour, and
  `GLON-ALPHA-LAWS` root contract) but still contains stale internal line
  numbers (`r0_s1_runtime.c:3089-3260` for arithmetic, while the current
  arithmetic emitter is around lines 4228-4265) and old counts/references.
- These published snapshots should be treated as generated/copied artefacts,
  not as the runtime source of truth. For GL-SAFETY0 I used the root
  `GLON-ALPHA-LAWS.md`, actual runtime source and branch history as
  authoritative.

---

## 4. Investigation Method

- All crash/diagnostic reproductions ran in isolated child processes
  (`Python subprocess` with timeout), capturing exit code and signal, so a
  `SIGFPE`/`SIGSEGV` did not affect the session or other tests.
- Arithmetic cases used the minimal constrained native CLI built with the
  branch's normal flags (`make glon MODULES=`).
- Task-stack cases used a separate build with
  `MODULES=task MEM_PROFILE=server-https` (the constrained 64K profile cannot
  load `task.glon`); the task binary and copy of `glon-lib` were kept outside
  tracked files.
- Loader exhaustion was tested both through the CLI (generated large source)
  and with a standalone C probe compiled with
  `-fsanitize=address,undefined -fno-sanitize-recover=all` against current
  `r0_s1_runtime.c` and frozen `s1.c`.
- Raw S1 boundary arithmetic was tested with a standalone C probe emitting
  instructions into the frozen S1 assembler and running `s1_run`, compiled
  with the current Makefile's `-fwrapv` flag. This is intentionally separate
  from the higher-level tagged Glon arithmetic path.
- Existing `SIN!`/`judge` coverage was tested with wrapper source forms
  (`e: judge [ ... ] print sin? e`) and compared with existing `SIN!` tests
  and source routines.
- Native/WASM comparison was limited to source inspection and existing
  artifacts because no Emscripten/Clang/WebAssembly compiler is installed on
  this host (`emcc`, `clang`, `wasm-ld`, `wasm-opt` absent; `node v24.22.3`
  present). The tracked standalone WASM is documented as stale and fails its
  own node test.

**Evidence labels used in this report:**

- **REPRODUCED** — observed by executing current code in an isolated process.
- **SOURCE-INSPECTED** — established by reading current source/docs without
  triggering the path.
- **THEORETICAL / UNREPRODUCED** — expected from source or documentation but
  not executable on this host (notably current WASM build behavior).

---

## 5. Safety Defect Inventory

| ID | Area | Status | Observed current behaviour | Intended policy / risk | Above S1? |
|---|---|---|---|---|---|
| S0-01 | Glon `/` by zero | **REPRODUCED** | `[ print / 1 0 ]` and `[ e: judge [ / 1 0 ] print sin? e ]` terminate with `SIGFPE` (signal 8), no output. | Should trap division by zero with structured catchable `SIN!`; `judge` should catch it. | **Yes** — validate divisor in emitted native before `HOST_DIV`; raise via existing SIN machinery. |
| S0-02 | Modulo by zero | **REPRODUCED (raw); GLON unavailable** | No Glon `mod` native is bound in current init (`+ - * / = < > <= >= print ...`); raw `masm` `[ LIT 1 LIT 0 MOD ... ]` terminates with `SIGFPE`. | If/when Glon exposes modulo, it should trap; raw `MOD` is under trusted RAW. | **Yes for Glon modulo**; raw `MOD` needs frozen-S1/RAW policy. |
| S0-03 | Integer overflow/underflow (`+ - *`) | **REPRODUCED** | `+ 576460752303423487 1` prints `-576460752303423488`; `- -576460752303423488 1` prints `576460752303423487`; `* 576460752303423487 2` prints `-2`. `judge` returns the wrapped value; `sin?` is `0`. | Ordinary Glon arithmetic should trap overflow/underflow with structured catchable errors; wrapping arithmetic separate if needed. | **Yes** — operand/result range checks in emitted native; no new primitive. |
| S0-04 | Negation / division at boundaries | **REPRODUCED** | `0 - min` (`- 0 -576460752303423488`) prints `-576460752303423488`; `min / -1` prints `-576460752303423488`; no `SIN!`. Raw S1 probe: `HOST_NEG(INT64_MIN)` wraps to `INT64_MIN`; `HOST_DIV/MOD(INT64_MIN,-1)` raise `SIGFPE`. | Tagged Glon `0 - min` and `min / -1` should trap; raw S1 cell semantics must be specified separately. | **Yes for Glon**; raw S1 boundary requires raw/frozen decision. |
| S0-05 | Malformed arithmetic operands | **REPRODUCED** | `+ none 1` -> `1`; `/ none 1` -> `0`; `< none 0` -> `0`; `+ "A" 1` -> `2066` (payload/address-derived, varies); `+ [1 2] 1` -> `2600`; `print "A"` prints a payload-derived integer; `judge` sees no error (`sin?` output `0` after extra print). | Arithmetic, comparisons and `print` should require `T_INT` and raise catchable `SIN!` `'type` with operation id/offending value. | **Yes** — add tag checks in emitted native before untagging by `/16`. |
| S0-06 | Loader allocation failure invalid write | **REFUTED on current runtime** | `lalloc` returns `-1`; `make_block`, `make_context` and masm call sites check it; oversized source (35×500-byte literals) exits 1 with `** resource error: loader_exhausted`; C ASan/UBSan probe reports `err=1 kind=3 b_none=1 hp_restored=1` with no sanitizer error. | Clean parse/resource failure, rollback, no invalid write. | **Yes — already fixed above S1**; raw `HOST_ALLOC` still unchecked (S0-11). |
| S0-07 | Main-world data/return stack overflow | **REPRODUCED (mitigated)** | Unbounded recursion exits 1 with `[dump] ...` and `** halted (no SIN!: a machine-level fail-stop)`; no signal; `judge` around recursion still halts rather than catching. | Ordinary Glon stack exhaustion must not overwrite code/silently corrupt; current guard/sentry converts to clean fatal fail-stop; main-world catchability is a policy decision (laws currently make it fatal). | **Yes — fixed above S1 for ordinary Glon**, with the K1 raw gap noted below. |
| S0-08 | Stack underflow / raw masm stack excursion | **REPRODUCED / SOURCE-INSPECTED** | Raw `DROP` on empty stack halts cleanly with stack sentry (`invalid SP`); raw `masm` push loop hits `bad opcode` after overwriting code between steps, then stack sentry halt (`MACHINE-INTEGRITY-AUDIT` K1 known unresolved). | Ordinary runtime guard covers evaluator steps; raw `masm` between steps is acknowledged K1 and needs a frozen-S1 data-stack limit or RAW restriction. | **Ordinary Glon: yes / mitigated**; **raw K1: no, needs frozen S1 or RAW trust decision**. |
| S0-09 | Managed-heap exhaustion | **REPRODUCED (mitigated)** | Raw allocator request beyond managed heap and ordinary `reduce` of twenty 500-byte strings both exit 1 with `** halted (no SIN!)`; no signal; `judge` does not catch. | Clean fail-stop; laws currently classify OOM as fatal/unjudgeable. | **Clean fail-stop above S1**; making OOM catchable would require careful pre-reserved error/landing design (policy question). |
| S0-10 | Loader-heap exhaustion | **REPRODUCED clean / REFUTED defect** | 35×500-byte literals parse fails `RESOURCE_ERROR / loader_exhausted`; hp/symbol state rolled back; ASan/UBSan clean; parsed session remains resumable. | Clean resource error, no invalid write/rollback. | **Yes — already fixed above S1**. |
| S0-11 | Raw S1 unchecked memory / host allocation | **REPRODUCED (RAW)** | Raw `LIT 99999999 @` and raw `LIT 0 LIT 99999999 !` -> `SIGSEGV`; raw `LIT -1 @` read out-of-array returned a value without trapping; raw `LIT 1000000 ALLOC` returned address `33024` and moved `HP` far past the managed-heap limit without fault. | Frozen S1 has no bounds checks; RAW is documented trusted/unsafe trapdoor. | **No for raw S1 itself** (needs frozen S1 bounds or restricting RAW); only mitigable by narrowing exposed RAW. |
| S0-12 | Unchecked prelude `block-at` / `block-len` | **REPRODUCED** | `block-at [1 2] 100000` -> `SIGSEGV`; `block-at [1 2] 5` and index 2 returned `0` (read outside block); `block-len "abc"` returned `3` and `block-len 5` returned `0`; `judge` does not catch because the helper is unchecked raw masm. | Public prelude helpers over ordinary blocks should validate block tag and bounds and return the documented result or raise catchable `SIN!`; raw variants can stay internal. | **Yes** — rewrite/validate helpers above S1. |
| S0-13 | Existing `SIN!`/`raise`/`judge` coverage | **REPRODUCED** | `SIN!` machinery works for raised errors (string type errors, unbound-word, escape law, task stack exhaustion); it does **not** cover arithmetic division-by-zero, overflow, malformed operands, main-world stack/heap OOM, or loader parse errors (the latter two are fatal/resource outcomes by design). | Core arithmetic should use existing `emit_raise_fields`/`r_raise3` pattern to raise catchable `SIN!`; no new language feature needed. | **Yes for arithmetic/malformed/block helpers**; OOM/main-world stack policy needs decision. |
| S0-14 | Native vs WASM differences | **SOURCE-INSPECTED / UNREPRODUCED** | No Emscripten/Clang installed; tracked `.wasm` stale (`standalone/glon.wasm` from 2026-09-17 predates `glon_run`/`masm`; `node standalone/node_test.js` fails with `GLON_TEST FAIL: expected [[1,1],[1,2],[1,3]], got []`). `Makefile` native CFLAGS has `-fwrapv`; `WASM_FLAGS`/`STANDALONE_FLAGS` do not. Native `intptr_t` 64-bit tagged range ±2^59; wasm32 ±2^27. Native `/ 0` raises SIGFPE; wasm division/modulo typically traps at instruction level. Frozen `HOST_PRINT` uses `%ld`; long is 32-bit on WASM/Windows, 64-bit on Linux. | Must define one canonical Glon arithmetic policy across targets, avoid relying on compiler wrap/UB, align print width/output, and rebuild/test WASM with pinned Emscripten. | **Mostly yes above S1** for Glon-level checks and runtime print implementation; raw S1 host C UB/frozen `%ld` needs policy/frozen decision. |

### 5.1 Reproduced exact observations (representative)

All ordinary Glon tests ran via the constrained minimal native binary built
with `-std=c17 -fwrapv ...`. Outputs are from isolated processes:

| Input source / case | Exit / signal | Output / note |
|---|---:|---|
| `[ print / 1 0 ]` | `SIGFPE` (-8) | no output |
| `[ e: judge [ / 1 0 ] print sin? e ]` | `SIGFPE` (-8) | no output; `judge` never runs |
| `[ print + 576460752303423487 1 ]` | 0 | `-576460752303423488` |
| `[ print - -576460752303423488 1 ]` | 0 | `576460752303423487` |
| `[ print * 576460752303423487 2 ]` | 0 | `-2` |
| `[ print - 0 -576460752303423488 ]` | 0 | `-576460752303423488` |
| `[ print / -576460752303423488 -1 ]` | 0 | `-576460752303423488` |
| `[ e: judge [ + 576460752303423487 1 ] print sin? e ]` | 0 | `-576460752303423488` then `0` (`sin? e` false; no error) |
| `[ print + none 1 ]` | 0 | `1` |
| `[ print + "A" 1 ]` | 0 | `2066` in one process; address/payload-dependent (elsewhere `2065`/`2066`), not a valid integer operation |
| `[ print + 'foo 1 ]` | 0 | `70` |
| `[ print + [1 2] 1 ]` | 0 | `2600` (address/layout-dependent) |
| `[ print / none 1 ]` | 0 | `0` |
| `[ print < none 0 ]` | 0 | `0` |
| `[ e: judge [ print "A" ] print sin? e ]` | 0 | `2065` (or similar payload-derived number), then `0` |
| `f: func [n] [ f + n 1 ] f 0` | 1 | `[dump] ... ** halted (no SIN!: a machine-level fail-stop)` (return-stack guard; no signal) |
| recursive `f 0` inside `judge` | 1 | same fatal halt; not caught |
| raw `LIT 100000 LIT 5 CALL alloc` (heap OOM) | 1 | clean `halted (no SIN!)`; `judge` does not catch |
| `reduce` of 20 × 500-byte string literals | 1 | clean `halted (no SIN!)` at heap frontier `HP=39952` |
| 35 × 500-byte literal source | 1 | `r0_s1: heap exhausted` + `** resource error: loader_exhausted` |
| raw `masm [ LIT 1 LIT 0 MOD ... ]` | `SIGFPE` (-8) | raw S1 host `MOD` zero |
| raw `LIT 99999999 @` | `SIGSEGV` (-11) | raw S1 unchecked read |
| raw `LIT 0 LIT 99999999 !` | `SIGSEGV` (-11) | raw S1 unchecked write |
| raw `LIT 1000000 ALLOC PRINT` | 0 | prints `33024`; `HP` advanced without limit check |
| raw `masm [ Lloop: LIT 1 BRANCH Lloop ]` | 1 | `s1: bad opcode 13150 at 24564` + stack sentry `main data-stack overflow (SP < code)`; reveals K1 between-step overwrite |
| `block-at [1 2] 100000` inside `judge` | `SIGSEGV` (-11) | public prelude raw helper |
| `block-len "abc"` inside `judge` | 0 | `sin?` result `0`; `block-len` treated string as block and returned `3` |

Raw S1 boundary probe (`s1.c`, `-fwrapv`; raw 64-bit cell domain, not tagged
Glon payload domain):

| Raw S1 HOST operation | Result |
|---|---|
| `NEG(INT64_MIN)` | `-9223372036854775808` (wraps with `-fwrapv`) |
| `ADD(INT64_MAX, 1)` | `-9223372036854775808` (wraps) |
| `SUB(INT64_MIN, 1)` | `9223372036854775807` (wraps) |
| `MUL(INT64_MAX, 2)` | `-2` (wraps) |
| `DIV(INT64_MIN, -1)` | `SIGFPE` (native x86 idiv overflow) |
| `MOD(INT64_MIN, -1)` | `SIGFPE` |
| `DIV(1, 0)` | `SIGFPE` |
| `MOD(1, 0)` | `SIGFPE` |

### 5.2 Source-inspection / theoretical findings

- **Arithmetic implementation:** `emit_native` in `r0_s1_runtime.c:4098-4267`
  evaluates two expressions, then unconditionally divides both by `16`
  (`LIT 16 HOST_DIV`) and applies the host operation (`HOST_LE`, `HOST_ADD`,
  `HOST_SUB`, `HOST_MUL`, `HOST_DIV`, `HOST_LT`, `HOST_GT`, `HOST_GE`) with
  no tag check and no overflow/zero check. Tagging multiplies by `16` at
  line 4264. `print` (line 4106-4112) similarly divides by `16` and calls
  `HOST_PRINT` without type check.
- **Equality** is explicitly type-safe (`=`, lines 4180-4220) and was not
  affected; only the arithmetic/comparison/`print` paths are unchecked.
- **Existing SIN machinery:** error core at `r0_s1_runtime.c:2659-2844`
  provides `emit_raise_fields`, `r_raise3`, `emit_raise_unwind`,
  `emit_trap_landing`, task stack-exhausted SIN at
  `emit_stack_exhausted_routine` (lines 2821-2833). Current raise sites
  include unbound-word (`emit_raise_unbound_routine`), escape, `sin-field`,
  `raise` non-SIN, `judge` non-block. There is no arithmetic raise site.
- **Stack guards:** `emit_ds_guard` (`r0_s1_runtime.c:2859-2902`) emits a
  data-stack and return-stack guard at SUBEXPR entry; `emit_collect` has an
  independent return-stack guard. `R0S1_DS_GUARD=64`, `R0S1_RS_GUARD=112`;
  main-world exhaustion goes to `HOST_DUMP; HALT` unless in an M1 task, where
  it raises `machine stack-exhausted` with reason 3 or 5. The raw `masm` K1
  gap is documented in `MACHINE-INTEGRITY-AUDIT.md`: a masm word can push
  between guard samples; fixing it requires an S1 data-stack limit (frozen
  change) or RAW restriction.
- **Heap allocator:** `emit_alloc` (`r0_s1_runtime.c:2534-2626`) enforces the
  managed-heap bound, retries after one collection, then `HOST_DUMP; HALT`
  on genuine OOM. Loader `lalloc` (`r0_s1_runtime.c:77-80`) now returns `-1`
  with `parse_fail_set` by all callers; `make_block`/`make_context`/masm
  checks return `R0_NONE`/error and rollback.
- **Raw trapdoor:** `r0_s1_runtime.c` assembles `raw`/`masm` tokens including
  `@`, `!`, `DIV`, `MOD`, `ALLOC`, `HOST`; raw words execute without Glon tag
  or bounds checks by design. Frozen `s1.c` host switch has no address/heap/
  stack checks, and raw `HOST_ALLOC` bumps `M[REG_HP]` without limit.
- **Native/WASM:** `Makefile` CFLAGS line 2 has `-fwrapv`; `WASM_FLAGS`
  (lines 192-196) and `STANDALONE_FLAGS` (lines 226-230) do not. `r0_s1.h`
  and `s1.h` use `intptr_t` (`cell`), so wasm32 uses 32-bit cells and a tagged
  range around ±2^27 vs native ±2^59 (documented in laws/spec and Issue #10
  tests). `standalone/glon.c` has its own host_print and fixed 16 KiB source
  ABI; `docs/language/wasm-abi.md`/`GLON-WASM-ABI.md` document stale committed
  `.wasm` artifacts and require `make wasm-standalone` with Emscripten.
- **Unchecked structured forms:** `docs/language/spec.md` still marks
  non-block `do`/`either`, missing/extra arguments, `func` spec shape, and
  result-set collapse as unchecked/UNRESOLVED; these were documented in
  GL-FV0-DS and remain source-inspected limitations (not re-enumerated as new
  arithmetic failures here).
- **Prelude block helpers:** `jupyter/prelude.glon:75-77` defines `block-len`
  and `block-at` as raw `masm` with no type/range checks. Existing M3D managed
  block tests have a separate checked `block-at` definition; the ordinary
  prelude helper is unchecked.

---

## 6. Existing `SIN!` / `raise` / `judge` Capability Assessment

The current runtime fully implements the `SIN!` value/control-flow mechanism
and it is usable for structured errors above S1:

- Constructed errors work and are catchable (`create-sin`, `sin?`,
  `sin-type`, `sin-id`, `sin-arg`, `raise`, `judge`); existing suite passed
  the full `r0_s1_error_tests` set before the unrelated traffic-test hang.
- Library-level validation already raises catchable `SIN!`s: e.g.
  `s/+ 1 "a"` is caught by `judge` as a `type` error (observed `sin? e == 1`).
- Unbound WORD/GET-WORD lookups now raise `'unbound-word` (`5d5890d`);
  escape-law violations raise `'escape`; task stack exhaustion raises
  `SIN! [machine stack-exhausted <3|5>]` and is caught by a task's judge
  (observed output `1` on `task_stack_judge.glon`).
- **What it cannot currently handle:**
  - division/modulo-by-zero at the host operation: process signal kills before
    any raise;
  - overflow/underflow/boundary division: silently wrapped, never raised;
  - malformed arithmetic operands: silently untagged, never raised;
  - main-world stack exhaustion and managed-heap OOM: deliberate fatal
    machine fail-stops (laws currently say unjudgeable; observed clean halt,
    `judge` did not catch);
  - loader exhaustion: parse-time `RESOURCE_ERROR` before execution (not a
    runtime `SIN!`; observed clean resource outcome);
  - raw S1 memory/divide faults: no checks by design.
- **Implication:** the existing error mechanism is sufficient for a
  structured arithmetic policy without new language features or S1
  primitives. Arithmetic checks can call the same `emit_raise_fields`/
  `r_raise3` path; care is needed that the guard/error landing has room and
  that checks themselves do not overflow or rely on C undefined behaviour.

---

## 7. Minimal Regression Tests / Standalone Reproductions

All investigation reproductions are committed under
`research/runtime-safety/repro/`:

- `run_repros.py` — isolated-process runner. It:
  - runs each `.glon` case in a child with a timeout;
  - generates ordinary heap-OOM and loader-OOM sources in a temp directory;
  - compiles and runs `loader_oom_probe.c` (optionally with `--sanitize`
    AddressSanitizer/UBSan);
  - compiles and runs `s1_boundary_probe.c` against frozen `s1.c` with
    `-fwrapv`;
  - optionally runs the task test with `--task-glon`;
  - prints a table of observed outcomes and classifies expected-safe cases as
    `PASS`/`DEFECT`, raw trapdoor cases as `RAW-OBSERVED`;
  - exits non-zero on defects unless `--observe` is supplied.
- `cases/*.glon` — 23 minimal standalone source files covering every category
  (arithmetic, malformed operands, stack/heap/loader, prelude block helpers,
  raw/masm trapdoor, task stack).
- `loader_oom_probe.c` — minimal loader-exhaustion parse/rollback probe that
  returns exit 0 only when `err=1`, `R0S1_PARSE_LOADER_EXHAUSTED` (kind 3),
  `R0_NONE`, and restored `GC_LOADER_HP` are observed. It was also run clean
  under `-fsanitize=address,undefined -fno-sanitize-recover=all`.
- `s1_boundary_probe.c` — raw S1 host-cell boundary probe (negation and
  division/modulo at `INT64_MIN`, add/sub/mul overflows, divide/modulo by
  zero), compiled against frozen `s1.c` with `-fwrapv`.
- `README.md` — build/run instructions and interpretation.

Run example:

```sh
make glon MODULES=
python3 research/runtime-safety/repro/run_repros.py --observe
python3 research/runtime-safety/repro/run_repros.py --observe --sanitize
# task-enabled:
make glon MODULES=task MEM_PROFILE=server-https
cp glon /tmp/glon-task
make glon MODULES=
python3 research/runtime-safety/repro/run_repros.py --observe --task-glon /tmp/glon-task
```

Observed result on the authoritative baseline (also with `--sanitize` and
`--task-glon`):

```text
summary: 10 PASS/MITIGATED, 13 DEFECT, 13 RAW-OBSERVED, 0 SKIP
```

The 13 DEFECT cases are: `/ 1 0` SIGFPE; `+ max 1`, `- min 1`, `* max 2`,
`0 - min`, `min / -1`, and all five malformed arithmetic/print cases returning
wrapped/nonsensical values without `SIN!`; plus prelude `block-at` OOB
(SIGSEGV) and `block-len` wrong type. The PASS/MITIGATED cases are main-world
stack exhaustion (clean halt), main-world heap OOM clean halt, loader
exhaustion clean resource error + ASan/UBSan clean probe, `s/from-int` min/max
boundaries, and task stack catchability; the 13 RAW-OBSERVED cases document
the trusted trapdoor and raw S1 cell boundary behaviour.

---

## 8. Recommended Remediation Sequence

No fixes are implemented in this task. The proposed order keeps each change
small, above frozen S1, and independently testable:

### Phase 0 — Approve arithmetic and role boundaries

1. Confirm the canonical **ordinary Glon tagged integer value domain** on each
   target (`[-2^59, 2^59-1]` native 64-bit; `[-2^27, 2^27-1]` wasm32) and
   decide whether a portable-language subset or target-range behaviour is
   normative.
2. Define exact `SIN!` `type`/`id`/`arg` shapes for:
   - non-integer arithmetic/comparison/`print` operands (e.g. `'type` + native
     name + offending value, aligned with existing `s/` and `s/from-int`);
   - division by zero (`'divide` / `'zero` or chosen type/id + operand);
   - integer overflow/underflow, including `min / -1` and `0 - min`.
3. Define the **explicit wrapping arithmetic** API separately (e.g. a named
   library/word set or documented primitive-free helper) rather than relying
   on compiler `-fwrapv` as the implicit user policy.
4. Decide whether main-world stack exhaustion and managed-heap OOM remain
   fatal fail-stops (current laws) or become catchable; and confirm RAW/masm
   stays a trusted trapdoor or is restricted.
5. Record `-fwrapv` versus WASM flags and raw S1 cell semantics in
   `GLON-ARCHITECTURE-MEMORY.md` and decide how raw `HOST_DIV`/`MOD` boundary
   faults are treated.

### Phase 1 — Arithmetic core checks in emitted S1 (above frozen S1)

In `emit_native` (`r0_s1_runtime.c`):

1. Before untagging operands, check both tags are `T_INT` for `+ - * /`,
   `< > <= >=`, and check the single operand tag for `print`; raise catchable
   `SIN!` via current error-core path on mismatch. Ensure no printf/output
   happens before the check and no malformed value is placed in an error that
   violates the escape/binding rules.
2. For `/`, check divisor payload is nonzero and `a/min / -1` overflow before
   `HOST_DIV`; raise catchable `SIN!`.
3. For `+`, `-`, `*`, check result fits the tagged-integer payload range
   without overflowing the check itself (implement range tests in emitted S1
   using existing S1 operations or checked decomposition; do not depend on C
   signed overflow). Raise catchable `SIN!` on failure before tagging.
4. Ensure `print` prints only validated integers and agrees across native/WASM
   widths; if frozen `HOST_PRINT`'s `%ld` truncation on wasm32/Windows is
   unacceptable, emit decimal output through `HOST_PUTCHAR` above S1 or define
   and test the supported range.
5. Keep `-fwrapv` for native raw S1 cell portability unless/until raw host
   arithmetic policy changes, but do not rely on it for Glon-level arithmetic
   correctness.
6. Add focused regression tests for every native and boundary value (max+1,
   min-1, max*2, 0-min, min/-1, divide/modulo zero, all non-int tags), in both
   raised and `judge`-caught forms, and check stack/GC error paths.

### Phase 2 — Validate prelude/library memory helpers (above S1)

1. Make public `block-len`/`block-at` in `jupyter/prelude.glon` (and copies
   such as `demo/shop/common.glon`/bootstrap) check `T_BLOCK` and index range
   before reading; decide return convention for out-of-range/malformed input
   (return `none`/zero results vs raise catchable `SIN!`) and align with
   documented M3D/managed-block semantics.
2. Keep unchecked raw helpers private/internal (`raw-*` names) and document
   them as trusted.
3. Add regression tests for out-of-range indices, negative/non-integer
   indices, wrong-type operands, managed vs loader blocks, and strings used as
   blocks.

### Phase 3 — Preserve/confirm stack, heap and loader boundaries

1. Keep loader checks/rollback; add/retain the `loader_oom_probe.c`
   regression (including ASan/UBSan run) and generated CLI source test.
2. Keep current ordinary Glon stack guards/sentry; add tests for exact
   boundary depth and post-failure session recovery. If policy changes
   main-world stack exhaustion to catchable, implement via existing SIN landing
   without relying on spare stack beyond the 64-cell guard; verify no code
   overwrite.
3. Keep managed-heap OOM clean fail-stop; if catchable OOM is desired, design a
   pre-reserved error path first (cannot allocate the SIN payload after heap is
   full) and test repeated OOM recovery.
4. Document/accept raw K1 limitation (`MACHINE-INTEGRITY-AUDIT.md`): a
   between-step masm data-stack excursion can overwrite code; resolving fully
   requires frozen-S1 change or restricting RAW, which is **not** authorized
   here.

### Phase 4 — Native/WASM parity

1. Install a pinned Emscripten toolchain in the controlled future test
   environment (repository records Emscripten 3.1.69 works; 7.0.1 does not
   link standalone) and rebuild all WASM targets from current sources; do not
   rely on stale tracked `.wasm` files.
2. Ensure the Phase 1 arithmetic checks compile identically for wasm32 and
   check exact boundary constants ±2^27; verify division-by-zero/malformed
   operands are stopped by runtime checks before any host/wasm trap, and that
   overflow checks do not depend on C signed overflow or `-fwrapv` differences.
3. Add native/WASM differential tests for arithmetic boundaries, `print`,
   `s/from-int`, and the existing integrity parity scripts.
4. Document raw S1 host differences (native SIGFPE vs wasm trap; `%ld` long
   width) as trapdoor/platform limitations until resolved by policy.

### Phase 5 — Documentation and test integration

1. Update authoritative `GLON-ALPHA-LAWS.md` and synchronize/regenerate
   `docs/language/*` copies after remediation; record arithmetic/trap policy
   and decisions in `GLON-ARCHITECTURE-MEMORY.md`/`MEMORY.md`.
2. Integrate the new focused regression tests into targeted test targets
   (avoid the currently hanging traffic simulator test 8 until separately
   fixed); keep `./check-frozen-s1.sh` passing and frozen S1 untouched.
3. Do not change existing application data, deployment state, or frozen S1;
   no eighth primitive.

---

## 9. Which Defects Can Be Resolved Above S1?

| Defect | Resolvable above frozen S1? | How / constraint |
|---|---|---|
| S0-01 Glon `/` by zero | **Yes** | Check divisor in emitted `emit_native` before `HOST_DIV`; raise `SIN!` via existing error core; no new primitive. |
| S0-02 Glon modulo by zero (if exposed) | **Yes** | Same as division above S1; raw `MOD` remains RAW trapdoor unless frozen S1 changes. |
| S0-03 Glon `+ - *` overflow/underflow | **Yes** | Range-check operand/result in emitted S1 around host ops; raise catchable `SIN!`; explicit wrapper arithmetic separate. |
| S0-04 Glon negation/division boundary (`0-min`, `min/-1`) | **Yes** | Range/divisor checks in emitted S1 before host operation/tagging. Raw S1 `HOST_NEG`/`DIV`/`MOD` cell boundary remains raw/frozen concern. |
| S0-05 Malformed arithmetic/comparison/`print` operands | **Yes** | Tag check `T_INT` in emitted native before untagging; raise `SIN!` `'type`. |
| S0-06 Loader allocation failure | **Already resolved above S1** | Current parser checks all `lalloc` returns/rolls back; verified by ASan/UBSan probe. |
| S0-07 Main-world stack exhaustion | **Yes — already mitigated above S1** | SUBEXPR guard + sentry clean fail-stop; policy decision if catchable SIN wanted. |
| S0-08 Stack underflow / raw between-step K1 | **Ordinary Glon: yes; raw K1: no without frozen S1 or RAW restriction** | Ordinary guard/sentry works; raw masm between steps can overwrite code; MACHINE-INTEGRITY-AUDIT explicitly says K1 needs S1 data-stack limit. |
| S0-09 Managed-heap OOM | **Clean fail-stop already above S1; catchable OOM needs design** | Allocator checks bound and halts cleanly. A catchable SIN after heap full cannot allocate its payload without a pre-reserved error path; do not assume trivial. |
| S0-10 Loader heap exhaustion | **Already resolved above S1** | Parser resource error + rollback; verified. |
| S0-11 Raw unchecked memory / raw `HOST_ALLOC` | **No for raw S1 itself; mitigable by restricting exposed RAW** | Frozen S1 `@`/`!`/`HOST_ALLOC` have no checks and cannot change; only reduce public raw surface/validate structured wrappers. |
| S0-12 Prelude `block-at`/`block-len` unchecked memory | **Yes** | Replace/validate public library helpers above S1; keep raw internals private/trusted. |
| S0-14 Native/WASM divergence | **Yes for Glon-level checks/print; raw host differences remain frozen/platform** | Same S1-emitted checks on both targets; pin/rebuild WASM; decide print implementation; raw SIGFPE/trap and `%ld` remain raw/frozen limitations. |

**Bottom line:** All core language-arithmetic and public-prelude-helper defects
can be fixed above frozen S1 using existing S1 primitives and existing
`SIN!` machinery, without an eighth primitive. The remaining irreducible
above-S1 boundary is the explicitly trusted RAW/masm trapdoor and frozen S1's
unchecked machine cells; fully securing raw S1 would require a decision to
restrict RAW or a future approved frozen-S1 change (or a formal model/contract
for trusted RAW).

---

## 10. Unresolved Questions and Assumptions

1. **Error identifiers/shapes:** exact `SIN!` type/id/arg conventions for
   non-integer operands, overflow, divide-by-zero and boundary division must be
   approved before implementation; the report recommends matching existing
   `type`/operation-name conventions used by `s/` wrappers and `s/from-int`.
2. **Tagged integer domain vs target width:** is the portable domain the native
   ±2^59 range, the wasm32 ±2^27 range, or should programs see target-dependent
   range? Tests currently mention both; a cross-target policy is needed.
3. **Wrapping arithmetic surface:** whether explicit wrapping words should be
   ordinary Glon library functions, `wrap/` vocabulary, or not exposed yet;
   `-fwrapv` should not silently define ordinary arithmetic semantics.
4. **Print width:** frozen `s1.c` `HOST_PRINT` uses `%ld`; native Linux 64-bit,
   Windows/WASM 32-bit. Should Glon `print` stay within `long` range or emit
   its own decimal output via `HOST_PUTCHAR` above S1?
5. **OOM and main-world stack catchability:** current laws deliberately make
   these fatal/unjudgeable; confirm whether intended arithmetic policy also
   covers resource faults or leaves them fatal machine fail-stops.
6. **RAW trapdoor scope:** should RAW/masm remain fully trusted unsafe, or
   should the runtime restrict/validate certain raw operations (e.g. forbid
   raw `HOST_ALLOC`/dangerous writes in ordinary library sources)? Any such
   restriction affects documented RAW ABI and stack switchers.
7. **WASM toolchain and stale artifacts:** current `.wasm` files in tree are
   stale; current WASM behavior not executable here. Need a pinned Emscripten
   (3.1.69 reported working) rebuild and parity run before claiming native/WASM
   equivalence.
8. **Traffic test hang:** full `./s1` hangs at traffic simulator test 8 on this
   baseline (matches prior documentation). It is outside GL-SAFETY0 scope but
   blocks using the single full binary as a clean gate until fixed/isolated.
9. **Test-suite coverage:** existing parse hardening/error/SIN suites pass
   before the traffic hang; the new arithmetic checks are not yet implemented
   and the committed `run_repros.py` currently reports 13 DEFECT cases by
   design.

### Assumptions made in this report

- The authoritative baseline is the remote branch
  `development/glon-worlds-w5.10` tip `f9a4bb1`, with runtime source equal to
  `dd235b2`; local worktree `research/glon-runtime-safety` was created from
  that commit without changing runtime source.
- Native test observations are for this Linux x86-64 host, GCC 14.2-style
  `cc`, with the Makefile's `-fwrapv` and `-O0` default. Compiler/version/flag
  changes can alter raw C undefined-behaviour outcomes; only raw S1 C UB cases
  and documented behavior are interpreted with that qualification.
- Malformed operand output values that depend on loader/managed-heap addresses
  (e.g. `+ "A" 1` -> `2066` or `2065`) are illustrative of the defect
  (type confusion), not stable cross-build numeric results.
- `make s1` / `make glon` builds changed only ignored build artifacts; no
  tracked runtime or frozen file was modified. The formal-verification
  worktree/branch was untouched.
- Resource/time/network measurements for this task are recorded below; no
  prover or additional toolchain installation was performed.

---

## 11. Evidence, Commands and Resource Notes

### 11.1 Key git evidence

| Check | Command / result |
|---|---|
| Current authoritative branch | `origin/development/glon-worlds-w5.10` = `f9a4bb10540de72dd5d847b0c30aa0ee4f8e0b26` |
| Latest runtime commit | `dd235b2b5811058b9660dcab3d4f23f0b56cf344` (`2026-12-03 03:39:21 +0000`, "Runtime/docs: clarify LOOKUP value and address modes") |
| Runtime diff tip vs dd235b2 | `git diff --stat dd235b2 f9a4bb1 -- s1.c s1.h r0_s1_runtime.c r0_s1.h r0_s1_layout.h m1_layout.h` empty |
| Frozen S1 | all five `s1-frozen-v1` blob IDs match; `bash check-frozen-s1.sh` -> OK at `f90496c2...` |
| main divergence | merge-base `7492dcd226b9c02824066a88be170911684ec4a3`; 140 main-only commits; 588 paths all under `docs/`; non-docs diff empty |
| main runtime | last changed `bf1edeb9140c0ca64d3f8b86db77e504a4a5e5c9` (2026-09-19) |
| main docs addition | `5e6864ccb639594ef098d1cd5ff37da9455c8561` (2026-11-17) added `docs/language/*` |
| root vs docs law copy | `diff -u GLON-ALPHA-LAWS.md docs/language/GLON-ALPHA-LAWS.md` shows 55 changed lines (vocab/unbound-word/stack updates only in root) |
| Study worktree | `/var/tmp/glon-safety0`, branch `research/glon-runtime-safety`; `/var/tmp/glon-fv0-ds` untouched |

### 11.2 Commands run

- `make glon MODULES=` -> clean build of constrained minimal native CLI.
- `make glon MODULES=task MEM_PROFILE=server-https` -> clean task-enabled
  build (used for task stack check).
- `make s1` -> clean build of full test binary; `./s1` ran through 972 `ok:`
  lines/all suites up to string ops, then stalled at traffic simulator test 8
  and was terminated.
- `bash check-frozen-s1.sh` -> OK.
- `python3 research/runtime-safety/repro/run_repros.py --observe
  --task-glon /tmp/opencode/glon-task` -> summary `10 PASS/MITIGATED, 13
  DEFECT, 13 RAW-OBSERVED, 0 SKIP`.
- Same runner with `--sanitize` -> same summary; ASan/UBSan loader probe clean.
- Isolated probes for arithmetic/malformed operands, stack recursion, heap
  OOM, loader OOM, raw S1 boundary, raw OOB memory, prelude block helpers and
  task stack exhaustion (sources committed under
  `research/runtime-safety/repro/`).
- `node standalone/node_test.js` against tracked stale
  `standalone/glon.wasm` -> `GLON_TEST FAIL: expected [[1,1],[1,2],[1,3]],
  got []`; `emcc`, `clang`, `wasm-ld`, `wasm-opt` absent; no WASM rebuild or
  current-WASM execution performed.

### 11.3 Files examined (representative)

- Runtime/architecture: `s1.c`, `s1.h`, `r0_s1_runtime.c`, `r0_s1.h`,
  `r0_s1_layout.h`, `m1_layout.h`, `Makefile`, `glon.c`, `r0_s1_session.c`,
  `r0_s1_show.c`, `r0_s1_error_tests.c`, `r0_s1_parse_hardening_tests.c`,
  `r0_s1_m2_tests.c`, `r0_s1_masm_tests.c`, `r0_s1_masm_bound_tests.c`,
  `GLON-ALPHA-LAWS.md`, `GLON-ARCHITECTURE-MEMORY.md`,
  `MACHINE-INTEGRITY-AUDIT.md`, `MEMORY.md`, `GLON-WASM-ABI.md`,
  `docs/language/{spec,verification,evaluation,host-abi,wasm-abi,laws}.md`.
- Prelude/library: `jupyter/prelude.glon`, `demo/shop/common.glon`,
  `demo/shop/strings-ext.glon`, `demo/shop/bootstrap.glon`,
  `modules/task.glon`.
- Branch/issue records: `ISSUE-10-FINAL-ACCEPTANCE.md`,
  `ISSUE-10-NATIVE-CI-REPAIR.md`, `README.md`, `BUILD.md`, `RELEASE.md`,
  `TESTING.md`, `ARCHITECTURE.md`; git histories/diffs via `git log`,
  `git diff`, `git ls-remote`, `git merge-base`, `git rev-parse`.

### 11.4 Resource notes

- Worktree `/var/tmp/glon-safety0` created from `f9a4bb1`; build artifacts and
  copied `/tmp/opencode/glon-task`/`glon-lib` are outside tracked files.
- Investigation used no prover, no production deployment, no existing
  application data changes and no implementation fixes. Only the report and
  reproduction scripts/cases under `research/runtime-safety/` are committed.
- Native toolchain observed: `cc` (Debian GCC 14.2.0-19), `node v24.22.3`;
  no Emscripten/Clang WASM compiler.
- The exact wall-clock/resource snapshot at finalization is reported in the
  final commit summary; no token/inference cost metric is exposed by this
  environment.

---

*End of GL-SAFETY0 report. Stop for review before implementing fixes.*
