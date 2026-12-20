# GL-FV1: Formal model and compositional verification of S1

**Branch:** `research/glon-formal-verification`. **Parent commit:** `4c0d7d16` (the GL-FV0 report).
**Subject:** frozen S1, `s1.c` and `s1.h` at tag `s1-frozen-v1` = `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.
**Tool:** Lean 4.33.1 (core only; no Mathlib, no `elan`), in an isolated directory outside the repository.
**Date:** 2026-12-21.

> **Proofs about the model, not about the C.** Every theorem in this report is a statement about the
> Lean model in `lean/S1/Model.lean`. Nothing here proves anything about `s1.c`, its compilation, or
> the machine code it becomes. The link between the model and the compiled C is **empirical** only
> (§5): differential testing and sanitizer cross-checks. Results are labelled **[Proved]** (checked by
> the Lean kernel), **[Measured]** (observed in this experiment) or **[Hypothesis]** (an argument not
> tested here).

## 1. Summary

| Objective (GL-FV1 brief) | Result |
|---|---|
| 1. The complete S1 execution model in Lean 4 | Done. 290 lines, of which 104 are the step semantics. It is parameterised by memory size and cell width. |
| 2. Undefined and invalid execution as explicit faults, distinct from runtime behaviour | Done. Six fault kinds. §3 shows, for each, what the real C does instead. |
| 3. Properties of SWAP, >R/R>, CALL/EXIT and BRANCH | **[Proved]** for SWAP, >R, R>, R@, EXIT, BRANCH, LIT and CALL, as the frozen assembler emits them. |
| 4. A composed word proved from contracts, without expanding its implementation | **[Proved]** for SUMSQ ( a b -- a·a+b·b ). It uses only the contracts of CALL, SQ, SWAP and HOST ADD. SQ is itself proved from EXIT's contract. |
| 5. Differential testing against frozen S1 | **[Measured]** 0 disagreements. The run covered 28 corpus programs and 60,000 random programs, of which 35,821 have defined behaviour, each under three compiler configurations. All 9 code encodings match the frozen assembler cell for cell. |
| 6. Proof-to-code ratios, assumptions and trusted components | §6, §7 and §8. |
| Verified vocabulary layer | Investigated in §9. Nothing was implemented. |
| Contextual burden | §10. The measured results are kept apart from the hypotheses. |

Every theorem depends only on Lean's three standard axioms (`propext`, `Classical.choice`,
`Quot.sound`). The proofs contain no `sorry`, `admit`, `native_decide`, custom axioms or `extern` code
(`lean/Audit.lean`). **[Measured]**

## 2. The model

`lean/S1/Model.lean` defines the following:

- **`Cfg`**: the memory size `N` (`MEM_CELLS`) and the cell width `w` (`intptr_t`), with the side
  condition that every address is representable. `c64` is the frozen 64-bit build. All theorems are
  proved for **every** `Cfg`, so they also cover the 32-bit (wasm32) and memory-profile builds of the
  model.
- **`Mem c`**: an array of `N` unbounded integers. Representability is a separate predicate, `fits`.
- **`step : Mem c → Outcome c`**: one iteration of the `for (;;)` loop in `s1_run`.
  - The result is `next s' (event?)`, `halt s'` or `fault f`.
  - `exec n s` runs at most `n` steps and collects output events (`putchar`, `print`, `dump`).

The C stack macros are modelled literally: `pop()` = `M[SP++]` and `push(v)` = `M[--SP] = v`, with
the registers stored in `M[0..3]` exactly as in `s1.c`.

**Size [Measured]:**

| File | Lines | Non-comment, non-blank lines | Role |
|---|---:|---:|---|
| `S1/Model.lean` | 290 | 194 | The model. 104 lines are the step semantics, from `pop` to `step`. |
| `S1/Exec.lean` | 244 | 182 | Run composition, frames, rewriting lemmas and the symbolic-execution tactics |
| `S1/Derived.lean` | 188 | 129 | Code of the derived words and their contracts |
| `S1/Compose.lean` | 169 | 125 | SQ, the HOST ADD contract and SUMSQ |
| `Runner.lean` | 103 | 72 | Executable model for differential testing |

For comparison, the C being modelled is `host()` plus `s1_run()`: 59 non-blank lines of `s1.c`. The
derived-word assemblers (`asm_branch` to `asm_call`) are 41 non-blank lines.

## 3. Faults: model compared with actual C behaviour

The model stops with a fault wherever C has undefined behaviour (UB). It also stops on the two error
paths that C defines, because those indicate invalid programs.

| Model fault | When | Actual C behaviour | Evidence (sanitizer build, 200 programs per kind per seed) |
|---|---|---|---|
| `oob a` | any index outside `M` | UB: an out-of-bounds array access | UBSan reports out of bounds in 200 of 200, seeds 1–3 **[Measured]** |
| `overflow` | signed overflow in ADD, SUB, MUL or NEG, in DIV or MOD of MIN by −1, in DROP's `SP++`, or in ALLOC | UB. Wraps on x86-64 GCC in practice. | UBSan reports signed overflow or negation overflow in all 104, 89 and 108 cases (seeds 1, 2 and 3) **[Measured]** |
| `divZero` | DIV or MOD by 0 | UB. SIGFPE on x86-64. | UBSan reports division by zero in 200 of 200 **[Measured]** |
| `unsequenced` | a stack access that also modifies the register it uses: `M[IP++]` with IP = 0, pop with SP = 1, a push target of 1, or a LIT whose push target is 0 | UB: unsequenced modification (C17 6.5p2) | UBSan cannot detect this. 157–173 of 200 ran to completion silently; the rest later went out of bounds **[Measured]** |
| `badOpcode op` | an opcode outside 0..7 | Defined: prints `s1: bad opcode …` and **returns** | The model reproduces C's memory, stdout and stderr exactly (the `agree (badop)` rows in §5) **[Measured]** |
| `badHost id` | a host id outside 0..15 | Defined: prints a message and **continues** | The model stops where C continues, a deliberate divergence. Of 200 such programs, 155–166 ran to completion in C; some reached later UB; one (seed 1) did not halt within 20 s. **[Measured]** |

Fault states are not compared in the differential test, because C's behaviour there is undefined
(except `badOpcode`, which is compared in full).

## 4. Proved properties [Proved]

A contract has the form `After n s Q`: from state `s`, exactly `n` steps run with no fault, no halt and
no output, and the final state satisfies `Q`. Each contract includes a **frame**: every cell outside a
stated footprint is unchanged. Code is required to be in place (`CodeAt`), and memory layout is given
as inequalities.

| Word | Cells | Steps | Contract in brief | Hypotheses | Proof lines |
|---|---:|---:|---|---:|---:|
| SWAP | 12 | 8 | ( a b -- b a ). Footprint: IP, SP, scratch A and B, and three stack cells | 8 | 3 |
| >R | 14 | 9 | ( x -- ) R: ( -- x ). Footprint: IP, SP, RP, two cells below SP, and the new R cell | 9 | 4 |
| R> | 14 | 9 | ( -- x ) R: ( x -- ) | 9 | 4 |
| R@ | 4 | 3 | ( -- x ) R: unchanged | 9 | 3 |
| EXIT | 17 | 11 | IP := R top; R pops; the data stack is unchanged | 9 | 4 |
| BRANCH t | 5 | 3 | IP := t; the data stack is unchanged | 6 | 3 |
| LIT v | 2 | 1 | ( -- v ) | 6 | 3 |
| CALL q | 21 | 13 | IP := q; R gets the continuation p + 21; the data stack is unchanged | 8 | 26, proved **from the LIT and >R contracts** plus 3 steps |
| HOST ADD | 2 | 1 | ( x y -- x+y ), provided x+y fits | 9 | 5 |
| SQ | 20 | 13 | ( x -- x·x ), then return to R top, provided x·x fits | 11 | 25: 2 steps plus **EXIT's contract** |
| SUMSQ | 56 | 61 | ( a b -- a·a+b·b ), resuming after itself | 15 | 54, **contracts only** |

All the encodings above (`swapCode`, `toRCode`, `callCode`, …) are compared with the frozen assembler's
output (`diff/encodings.c`), and all 9 match. **[Measured]** During this check, an off-by-one error in
my first transcription of `asm_call` was found and corrected: the continuation is p + 21, not p + 22.
The comparison is now part of `diff/run.sh`.

**Answer to GL-FV0's question, "did contracts compose without re-opening bodies?"** Yes, for
straight-line code with calls. `sumsq_spec` chains `call_spec`, `sq_spec`, `swap_spec`, `call_spec`,
`sq_spec` and `add_spec` with `After.seq`. Between contracts it transports facts with three generic
lemmas: `Frame.trans`, `Frame.mono` and `CodeAt.keep`. It never unfolds the code of CALL, SQ, SWAP or
EXIT, and it never steps through their instructions. **[Proved]**

**Not attempted:** conditionals (a 0BRANCH contract, as in the `max a b` candidate in GL-FV0 §11) and
loops (`sum 1..n`, which needs an invariant and a termination measure). SUMSQ was chosen because it
exercises CALL, EXIT, the return stack and a callee that is itself compositional. Conditionals and
loops are the obvious next step.

### What composition cost, and what it avoided [Measured]

- **Clean build of everything** (model, runner, all proofs): 30 s wall time, 90 s CPU time, peak
  memory 1.76 GB. `Derived.lean` takes 21 s and `Compose.lean` 6.8 s.
- **SUMSQ by full expansion:** in `lean/experiments/SumsqExpanded.lean` the same statement is proved
  by symbolically executing all 61 instructions, with no contracts.
  - It did **not** finish. I stopped it after 218 s, at 4.8 GB resident memory, because the machine
    (5.9 GB, with previous out-of-memory crashes) had 410 MB left.
  - This shows only that, with these tactics, expansion is at least about 30 times slower than the
    compositional proof and does not fit the available memory. It does not show that expansion is
    impossible.
- **The dominant proof costs were aliasing side conditions**, not arithmetic. Every memory read after a
  write needs "is this address different?". Early versions timed out; the cause was the
  simplifier's discharger running on side conditions under binders inside the model's do-notation.
  - Fixes: per-operation host equations (`host_add`, …), conditional access lemmas (`pop_ok`,
    `push_ok`, …), syntactic address normalisation, and an opaque `fitsB`.
  - These fixes are in proof infrastructure only. The model's meaning is unchanged, and the
    differential test was rerun afterwards.

## 5. Differential testing [Measured]

The harness is `diff/run.sh REPO OUT [SEED COUNT]`.

1. It checks that the tag `s1-frozen-v1` is `f90496c2…` and extracts the frozen files with `git show`.
2. It compiles them unmodified with three configurations: `-O0`, `-O2`, and
   `-O1 -fsanitize=undefined,address -fno-sanitize-recover=all`.
3. It intercepts `s1_run` with `-Wl,--wrap=s1_run` (`diff/wrap.c`), so that every program the frozen
   tests run is also captured. No frozen file is edited.
4. The Lean runner (`s1model`) executes the **model's own `step`**, so the code under test is the code
   the proofs are about. It does not use a re-implementation.

Comparison covers final memory (all cells), stdout and stderr byte for byte.

| Input | Programs | Model outcome | C agreement under O0, O2 and sanitizers |
|---|---:|---|---|
| `tests.c`, `adversarial.c`, `claims.c` (every `s1_run`) | 28 | 28 halt | 28 / 28 in each configuration |
| Random, seed 1 | 20,000 | 9,466 halt, 2,456 badop, 8,078 faults or out of fuel | 11,922 / 11,922 in each configuration |
| Random, seed 2 | 20,000 | 9,451 halt, 2,553 badop | 12,004 / 12,004 in each configuration |
| Random, seed 3 | 20,000 | 9,413 halt, 2,482 badop | 11,895 / 11,895 in each configuration |

Only programs whose model outcome is defined in C (`halt` or `badop`) are compared. The UB cases go to
the sanitizer cross-check in §3. In all, 35,821 random programs were compared, with 0 disagreements.

**Limits of this evidence:**

- The random generator writes short programs, starting at address 256, with biased operands. It is a
  sample, not an exhaustive test.
- The 28 corpus programs are the frozen test suite's own.
- Agreement on these inputs does not show that the model equals the C semantics in general. Only a
  proof about `s1.c` (for example VST, GL-FV0 §12) could show that.

## 6. Proof-to-code ratio [Measured]

| Measure | Value |
|---|---|
| Proof files (`Exec`, `Derived`, `Compose`), non-comment lines | 436 |
| Model (`Model.lean`), non-comment lines | 194 |
| Proof lines to model lines | about 2.2 : 1 |
| Verified S1 code (distinct cells: 12+14+14+4+17+5+2+21+2+20+56) | 167 cells |
| Proof lines per verified cell, overall | about 2.6 |
| Per-word proof lines, once the infrastructure exists | 3–5 for primitive-level words (symbolic execution); 25–54 for composed words |

GL-FV0 quoted about 9 : 1 for Rattle's `exprc`. That ratio is not directly comparable: `exprc` proves
compiler correctness, while this experiment proves the behaviour of fixed code sequences.

## 7. Assumptions

1. **The model is faithful to `s1.c`.** This is the central, unproved assumption, and §5 is the only
   evidence for it.
2. **Layout.** Every contract assumes the regions are ordered: registers and scratch (cells 0–9),
   then code, then data stack, then return stack. Contracts also assume the code is at least 10 cells
   in, that stack movements stay in their regions, and that the regions are disjoint. These layout
   hypotheses make up most of each contract's 6–15 hypotheses.
3. **Code integrity.** `CodeAt` must hold for the code a contract runs. The proofs show that each word's
   footprint misses the code, so code stays intact *within* a proof. Nothing external to the model
   (host services or other threads) is modelled.
4. **No I/O within verified words.** `After` requires an empty event trace. Words that print or call
   PUTCHAR, PRINT or DUMP need a trace-aware contract, which has not been done.
5. **Exact step counts.** Contracts state exact step counts. This is precise but brittle: any change in
   an expansion changes the count.
6. **Unbounded integers with an explicit `fits` check** stand for C's `intptr_t`. Each arithmetic
   contract requires its result to fit.

## 8. Trusted components

| Component | Trusted for |
|---|---|
| The Lean 4.33.1 kernel, plus `propext`, `Classical.choice` and `Quot.sound` | the proofs |
| The **model text** (`Model.lean`) | that the proofs say anything about S1 at all |
| The Lean compiler and runtime | the runner used in differential testing |
| GCC 11.4, glibc, `ld --wrap`, UBSan and ASan, Python 3.10, and the harness (`diff/`) | the differential and sanitizer evidence |
| Host services, the OS and the hardware | not modelled |

The Lean toolchain archive was downloaded from the official `leanprover/lean4` v4.33.1 GitHub release.
Its SHA-256 was **recorded** (`0376ac87487246b40dd077268c097e701f552e94c6d020d2373b50c7444fa22f`,
896,280,645 bytes) but **not compared with a published checksum**. Anyone who reproduces this work
should make that comparison.

## 9. A verified vocabulary layer [Investigation; nothing implemented]

The question is whether verified words could sit above the substrate, alongside ordinary words, without
changing S1 or the existing binding semantics.

**What the proofs show a verified word depends on [Proved, as hypotheses of the contracts]:**

1. its own code cells and its callees' code cells (`CodeAt`);
2. disjoint memory regions (layout inequalities);
3. register values on entry;
4. the contracts of everything it calls.

Nothing in a contract depends on names: contracts refer to addresses. This determines most of the
answers below.

| Topic | Finding |
|---|---|
| **Stack-effect contracts** | These arise naturally: every contract states its effect on the data and return stacks. A plain Forth-style stack effect ( a b -- b a ) is *not enough* for composition. Composition also needed the frame (what is untouched), the layout bounds, and the representability preconditions. **[Observed: each of these was used in the proofs as written; I did not test whether a weaker
contract would also suffice]** |
| **Memory-region contracts** | These were essential. `Frame` (footprint) and `CodeAt` (code integrity) are what make composition work. They are a lightweight separation-logic style. A verified layer would need declared regions per word: code, scratch (SWAP uses cells 8 and 9), and stack depth used below SP and RP. |
| **HOST service contracts** | `add_spec` is one, and it is straightforward for pure arithmetic and comparison. For I/O (PUTCHAR, PRINT, DUMP) and ALLOC, contracts must speak about traces and the heap pointer. For Glon's C services (TCP, SQL, HTTP), contracts can only be *assumed*, since their implementations are outside any model. **[Hypothesis]** |
| **Sealed or stable bindings** | Contracts bind to *addresses*, not words. A sealed binding would mean that the cells at a verified word's address are never rewritten, and that a caller's compiled CALL keeps targeting that address. Today Glon deliberately rejects sealing: DESIGN.md says "abstraction as a convenience, not as a boundary", and R0-S1-RESULTS.md calls `raw` "closed over its substrate but not sealed against it". GLON-VOCAB-1 members "may be read, called and assigned" from outside. A verified layer would therefore have to be *opt-in*, recording which addresses carry contracts. No change is proposed here. |
| **Invalidation on redefinition** | **[Hypothesis]** Redefining a word that a verified word calls invalidates the caller's guarantee whenever the call goes through the redefined binding. If the caller's compiled CALL targets the old address and the old code is not overwritten, the old guarantee still holds for the old code, but the program no longer means what the source says. Either case should be detectable at load time with a dependency record: verified word → (callee, address, contract hash). This needs checking against how R0 actually compiles calls, which this experiment did not examine. |
| **Coexistence of ordinary and verified words** | **[Hypothesis, supported by the contract structure]** S1 runs a single thread, so during a verified word's execution only its own code runs, *unless it calls unverified code*. Coexistence is safe when: (a) verified words call only verified words, or words with assumed contracts; (b) unverified code never writes into verified code or into a verified word's scratch cells *while the word is running*, which is automatic because nothing else is running; and (c) the layout and region conditions hold at each entry. The weak point is the shared scratch cells (8 and 9): any word may use them, so a verified word cannot keep a value there across a call to anything. |

## 10. Contextual burden: the original Glon hypothesis

Glon's primary objective is to reduce the context and reasoning an AI needs. This experiment measured
**text size only** (characters, without comments). **No token counts were taken**, and no comparison
with other languages was made.

**Measured:**

| Quantity | Size |
|---|---:|
| The formal model (memory and step semantics) | 6,516 chars |
| One contract statement (CALL, SQ, SWAP, ADD) | 398–529 chars each |
| The code of SWAP (as an S1 cell list) | 12 cells, about 40 chars |
| Reasoning infrastructure needed once (`After`, `Frame`, `CodeAt` and their composition lemmas) | 2,889 chars |
| **SUMSQ through contracts:** 4 contracts, the infrastructure, and SUMSQ's own code | **4,822 chars** |
| **SUMSQ through expansion:** all code definitions plus the model semantics | **6,960 chars**, *plus* following 61 steps of machine state |

**What the measurements show:**

1. **Per word, a contract is longer than the code it describes.** SWAP is 12 cells; its contract is
   about 430 characters, about 10 times longer. Most of the contract is layout and frame conditions,
   not the stack effect.
2. **What a contract saves is the semantics, not the code.** Without contracts, a reader needs the
   whole model (6.5 kB) *and* must simulate the steps. That simulation was too expensive even for Lean
   in the SUMSQ experiment (§4). With contracts, a reader needs only the contracts of the direct
   callees, never the callees' bodies. **[Measured: `sumsq_spec` refers to no callee code]**
3. **The cost is front-loaded.** The 2.9 kB of infrastructure is paid once. The context needed per
   additional composed word is then the contracts of its direct callees, about 0.4–0.5 kB each,
   independent of how deep the callees are. SQ's internal use of EXIT does not appear in SUMSQ's
   proof.
4. **The number of hypotheses grows with composition:** 6–9 for primitives, 11 for SQ and 15 for
   SUMSQ, nearly all layout bounds. Left unchecked, this would raise the burden. A region abstraction
   ("stack depth used: 4 below SP, 1 below RP") would keep it constant. **[Hypothesis]**

**Does verification increase or decrease the contextual burden?** The evidence here does not settle
it. For *using* a word, contracts decreased the burden in the one composed example: bounded,
callee-local context replaces whole-program simulation. For *writing* a verified word, the burden
increased: the infrastructure, the tactics, and a cost spread over layout bounds that the plain
program never states. Whether an AI can reason with contracts *without* loading implementations was
shown for the Lean checker, a mechanical reasoner. It was **not** tested with a language model. An
experiment with fixed prompts would be needed. **[Hypothesis, untested]**

## 11. Integer overflow: a separate semantic design question

This is recorded separately, as instructed, and is not resolved here.

- In the **model**, overflow and division by zero are *faults*: execution stops, because C gives them
  no meaning.
- In the **actual C**, they are undefined. On x86-64 GCC, overflow wraps and division by zero raises
  SIGFPE. **[Measured: UBSan reports in §3]**
- In the **Glon runtime** (`r0_s1_runtime.c`, observed at `459fe812`), integer division by zero kills
  the process even inside `judge`, overflow wraps silently, and arithmetic on non-integers produces
  address-derived values. These are GitHub issues **#16** (division by zero crashes the process) and
  **#17** (checked integer arithmetic by default).
- The question for the design is which semantics Glon *defines*: trap (the model's choice, and #17's
  proposal), wrap (current practice, but undefined in C), or saturate. A related question is whether
  wrapping arithmetic should be a separately named vocabulary. Whatever is chosen above S1 must be
  implemented without C UB (checked builtins or pre-checks). S1 itself stays frozen.
- **Effect on verification:** if Glon defines trapping arithmetic, the model's `overflow` and
  `divZero` faults become the *specified* behaviour of the level above S1, and contracts would need no
  `fits` preconditions where a structured error is acceptable. **[Hypothesis]**

The design question is recorded in OpenViking at
`viking://resources/glon/design-questions/integer-overflow-semantics.md`.

## 12. Reproducing

See `README.md` in this directory. In outline:

```sh
cd research/formal-verification/lean && lake build                       # model, runner, all proofs (about 30 s)
LEAN_PATH=.lake/build/lib/lean lean Audit.lean                            # axiom audit
../diff/run.sh /path/to/repo "$(mktemp -d)" 1 20000                       # encodings, corpus, random, sanitizers (about 50 s)
```

## 13. Open questions for review

1. Should GL-FV2 add a conditional (a 0BRANCH contract, `max a b`) and a loop with an invariant
   (`sum 1..n`)? This would test whether composition survives control flow.
2. Should layout hypotheses be bundled into a region abstraction before more words are verified?
3. Should the R0 evaluator image be targeted by translation validation (GL-FV0 §12)? That is where most
   Glon code actually runs.
4. Should a controlled experiment, with fixed prompts and no invented numbers, test whether a language
   model given only contracts reasons correctly about composed words?
5. How does R0 compile a call to a redefined word? This decides whether §9's invalidation rule is
   address-based or binding-based.
