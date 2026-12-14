# GLON-RUNTIME-EFFICIENCY-A — code-space efficiency

| | |
|---|---|
| Status | **Prototype complete; awaiting independent acceptance.** Not merged into the canonical runtime. |
| Branch | `runtime/eff-a-code-space` from `acct-r/runtime` 01bc59bc (the accepted resource audit) |
| Approval | GLON-RUNTIME-EFFICIENCY-AND-SAFETY-01, milestone A |
| Frozen S1 | unchanged: `s1.c`, `s1.h`, the opcode set, macro encodings and the layout constants |

## 1. What changed

The masm assembler (`assemble_raw` in `r0_s1_runtime.c`) used to expand every
`EXIT` into the frozen 17-cell S1 `EXIT` sequence and every `CALL` into the
frozen 21-cell `CALL` sequence. It now links through two shared routines that
the runtime emits once, straight after `main`:

| | Before (inline) | After (shared) |
|---|---|---|
| masm `EXIT` | frozen `asm_exit()`, 17 cells | `BRANCH r_masm_exit`, 5 cells |
| masm `CALL x` | frozen `asm_call(x)`, 21 cells | `LIT x LIT ret BRANCH r_masm_call`, 9 cells |
| `r_masm_exit` | — | one frozen `asm_exit()`, 17 cells |
| `r_masm_call` | — | `>R LIT REG_IP !` (push the return address, jump to the callee), 17 cells |

Only frozen S1 operations are used, encoded by the frozen assembler. The
return-stack effect of a masm `CALL` and `EXIT` is unchanged: `CALL` pushes
the return address and jumps, and `EXIT` pops it and jumps. Code that walks
the return stack sees the same frames. The runtime's own emitted code (the
evaluator and GC, 12,945 cells) is **not** changed. Option C of the audit
(shared linkage in cold runtime routines) is left for a later step with its
own benchmark gate.

**Build switch:** `-DR0S1_MASM_INLINE_LINKAGE` restores the inline forms
exactly. The sizes are exported as `R0S1_MASM_EXIT_CELLS` and
`R0S1_MASM_CALL_CELLS` in `r0_s1.h`. `raw_size()`, the pre-assembly size
calculation behind the masm code-limit check, uses them, so the bound check
stays exact.

## 2. Code-space results [measured, budget probe]

Runtime: 12,945 cells inline and 12,979 shared. The 34-cell difference is the
two shared routines.

| Library | Inline | Shared | Saved |
|---|---:|---:|---:|
| `prelude` | 416 | 308 | 108 |
| `binding` | 67 | 43 | 24 |
| `strings` | 304 | 256 | 48 |
| `strings-ext` | 504 | 432 | 72 |
| `loop` | 778 | 610 | 168 |
| `task` | 2,276 | 2,060 | 216 |
| `json` | 1,214 | 1,118 | 96 |
| `list`, `strings-text`, `block`, `parse`, `parse-r2` | 636 | 492 | 144 |

**Net gain after the 34-cell routines:** about 700 cells for prelude through
json.

**Firebird stack (estimated):** `buf` 252, `buf-hex` 48, `bin` 12, `tcp` 12.
These are counted EXIT/CALLs × 12 from `io-hardening/01` 58b17fd2, which this
branch doesn't contain. `buf` would drop from 1,466 to about 1,214.

**What fits now that didn't:** on the `server` profile, `loop` followed by
`task` didn't fit inline (task needs 2,276 with 1,882 free). Shared, it fits
with 208 cells left.

**Free code after the general base set** (prelude, binding, strings,
strings-ext): 3,684 inline against 3,902 shared.

## 3. Execution cost [measured]

**S1 instructions executed**, counted with an instrumented scratch copy of
`s1.c` (`-O2`, general):

| Workload | Inline | Shared | Change |
|---|---:|---:|---:|
| 400k × (`block-at` + `block-len`) in `loop/range` | 1,594,041,933 | 1,598,841,945 | +0.30 % |
| `tests/task-iter/loops.glon` (1M-step loop, nesting, recursion) | 1,680,107,202 | 1,686,112,695 | +0.36 % |

That is about 6 extra S1 instructions per masm call-and-return.

**Wall time:** 3 runs each, `-O2`. A 3M-step `loop/range` took 26.7–27.8 s
inline against 20.6–22.5 s shared. The block benchmark took 8.30–8.38 s
inline against 6.61–8.46 s shared.

The shared build was never slower, although it runs slightly *more*
instructions. I attribute this to host cache and branch-prediction effects
under WSL, not to the change, and claim only "no measurable slowdown".
Memory use (max RSS) is the same.

## 4. Correctness evidence

| Check | Result |
|---|---|
| Core suite `./s1`, shared | all tests pass |
| Core suite `./s1`, `-DR0S1_MASM_INLINE_LINKAGE` | all tests pass; the original code-identity test 13 (checksums against the pre-fix assembler) still passes **unchanged** |
| New masm tests 14a–14e | nested calls; 200-deep label recursion; the return-stack pointer identical after five runs (no leaked return addresses); masm → `run-block` → Glon → masm re-entry with RP balanced; measured cells per `EXIT`/`CALL` equal `raw_size`'s values |
| Test 13, shared variant | each shipped library emits exactly the reference size less 12 cells per `EXIT` and per `CALL` counted in its source. The count includes masm blocks without an arity (`masm [ … ]`) |
| masm bound tests | parameterised on `TAIL` = 4 + `R0S1_MASM_EXIT_CELLS`; pass on both builds. With inline linkage they reproduce the original numbers exactly (24-cell word, 30-cell remainder). |
| Behaviour | `traffic`, `linda`, `tuple-space` and `nasch` produce identical output on both builds |
| Wider regression targets (shared build) | 24 targets pass: `task-iter`, `task-iter-cli`, `json`, `json-j1`, `json-j2`, `iterators`, `host-values`, `lib1`, `task-runtime`, `mem-diff`, `https-bridge`, `sqlite`, `sec`, `patrol`, `kaka`, `machine-integrity`, `config`, `config-parity`, `config-general`, `desktop`, `site-capacity` (9 profiles), `config-costs` (124/124 after the catalogue commit), `config-manifest` (35/35, clean tree) |
| Frozen S1 | `check-frozen-s1.sh`: all frozen files unchanged (f90496c2) |

**Tests changed deliberately**, without weakening any assertion:
1. **`r0_s1_masm_bound_tests.c`:** the literal 21-cell tail became `TAIL`.
   The inline build checks the same numbers as before.
2. **`r0_s1_masm_tests.c` test 13:** the shared build predicts the exact size
   from the source instead of comparing checksums. The checksum comparison
   still runs on the inline build.
3. **The runtime audit (`r0_s1_tests.c`) forbids the word "continuation"** in
   runtime source. The new comment says "return address" instead; the audit
   itself is unchanged.

## 5. Library splitting and unused vocabulary

**Only masm words occupy code.** Ordinary `func` definitions live in loader
cells, so unused Glon-level vocabulary costs loader space but no code space.
Unused masm words occupy code as soon as their library is loaded.

| Candidate split | Now (shared) | Assessment |
|---|---:|---|
| `json` → decode / encode | 1,118 | `j/raw-utf8?` and `j/raw-escape` (about 900 inline) are the validators/encoders. A decode-only app could skip `j/raw-escape`. **Worth doing** when a decode-only user appears. |
| `task` → scheduler core / waits and timers | 2,060 | `tasks/run-loop` and `task-wait` are needed by any task user. The split would save only the timer/channel words, an estimated few hundred cells. **Low value.** |
| `loop` → `while`/`repeat` / `range` | 610 | 3 words used together. **No split.** |
| `buf` → core / `u16`/`u32` protocol words | ~1,214 | BUFFER-02 already moved hex into `buf-hex`. A protocol split would be decided with DeepSeek. **Defer.** |

**Recommendation:** don't split anything now. Shared linkage recovers more
than any single split, without changing the vocabulary. Split `json`
decode/encode only when a decode-only deployment needs the space.

## 6. Second executable code area — design only (not implemented)

**Problem.** Code shares the window `[256, 24,576)` with the main return
stack. `RS_INIT` is frozen and at least 4,096 return-stack cells are required,
so the code limit can't exceed 20,480 in any profile. A larger profile is no
remedy.

**Facts from frozen S1** [read from code]:
1. `IP` is a cell index into `M`, so the machine executes code anywhere in
   `M`, including above the managed heap.
2. The frozen emitter writes only at its private `here`.
   - `asm_reset()` can only return it to `CODE_BASE` (256), and there is no
     setter.
   - So the frozen assembler can never write into a second area, and code
     can't be assembled in region 1 and moved, because `here` can't be wound
     back.
3. The masm instruction set is built from 1-cell plain ops, 2-cell `LIT`,
   `ZBRANCH` and `HOST`, and the macro sequences `BRANCH`, `SWAP`, `>R`,
   `R>`, `R@`, `EXIT` and `CALL`, all composed from those.
4. The collector doesn't trace code cells. masm literals are constants or
   runtime addresses, never managed pointers, so a second area needs no GC
   change.
5. The only check that code is below the limit is the parse-time bound in
   `assemble_raw`/`raw_size`, plus the data-stack sentry comparing SP with
   `asm_here()`.

**Proposed design:**
- **Profile option `CODE2_CELLS`,** default 0, so existing profiles are
  unchanged.
  - When set, `glon-profile.sh` places the area at the top of `M`, above the
    loader, and adds it to the derived `MEM_CELLS`.
  - Nothing else moves: `HEAP_BASE`, `RS_INIT` and the stacks keep their
    places.
- **Region-2 writer** in the runtime, `asm2_*`: a cursor `here2` and functions
  that write the same `OP_*` encodings with `s1_set_mem`.
  - It needs only the plain ops, `LIT`/`ZBRANCH`/`HOST` and `BRANCH`.
  - With the shared linkage from this milestone, region-2 `EXIT` and `CALL`
    are branches to `r_masm_exit`/`r_masm_call` in region 1. So the writer
    never re-encodes the larger frozen macros.
  - `SWAP`, `>R`, `R>` and `R@` inside masm blocks are the remaining macros.
    Region 2 either re-encodes them, or calls one shared copy of each in
    region 1 (a 9-cell CALL to a 17-cell routine).
- **Start-up equivalence check:** at init, `asm2` encodes a reference
  sequence that uses every instruction into a scratch window, and compares it
  cell for cell (relative to its base) with the frozen emitter's encoding of
  the same sequence in region 1. Any difference is a fatal configuration
  error. This keeps the frozen encodings authoritative.
- **Placement policy:** the runtime and the base libraries stay in region 1,
  and library masm goes to region 2 once region 1 is down to a threshold.
  Simpler alternative: everything loaded after `prelude` goes to region 2.
- **Bounds:** `raw_size` is checked against the region the block will use.
  The data-stack sentry keeps comparing against region 1 only, because the
  stack can't grow into region 2.
- **Costs:**
  - memory is `CODE2_CELLS` per process;
  - there is no instruction overhead beyond the shared linkage;
  - the start-up self-check is a few hundred cells of work.
- **Risks:**
  - the region-2 writer becomes a second encoder that must track any future
    frozen-S1 change. There should be none while S1 is frozen, and the
    start-up check catches drift;
  - tools that print or checksum "the code region" need to learn about
    region 2.
- **Gate:** owner decision before implementation. The test plan would cover:
  - region-2 execution of every instruction;
  - cross-region `CALL` and `EXIT`;
  - exact bound refusal in each region;
  - the start-up equivalence check failing on an injected encoding fault;
  - the Firebird stack plus `json` loading on general.

## 7. Next steps
1. **Independent acceptance of this branch** by another agent: rerun §4 on
   both builds and review the deliberate test changes.
2. **Owner decision on option C:** shared linkage in cold runtime routines,
   with a benchmark gate.
3. **Owner decision on §6:** the second code area.
4. **Code-size catalogue:** the GPK-2 catalogue (`config/runtime.conf`,
   `config/libraries/*.library` `COST_CODE`) is updated in its own commit,
   separate from the runtime change. Before it, `config-costs` and
   `config-check` fail only on the changed code sizes.
5. **Pre-existing manifest issue, separate from this milestone:** a dirty
   tree's `source-dirty` manifest field can exceed Glon's 512-byte string
   literal limit, making the manifest unloadable (`too_large`). It was found
   with 18 uncommitted files and passes on a clean tree. Record it as a GPK-2
   follow-up: truncate or count the list.
