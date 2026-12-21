# GL-FV2 Phase 0: outstanding GL-FV1 obligations, proof rechecking and review package

> **Terminology note (added after the Phases 1–2 review):** this report originally used "independent checking"
> loosely. `leanchecker` is an **official kernel replay**, which is not independent. lean4lean is a **second kernel
> implementation** with **partial independence** (§4.2). **Genuinely independent proof checking has not been
> performed.** See `CHECKING-TERMS.md`.

**Branch:** `research/glon-formal-verification`. **Parent:** `04d0bf74`. **Date:** 2026-12-21.
**Frozen subject:** `s1.c` and `s1.h` at `s1-frozen-v1` = `f90496c26dc45c7a387d8fc8639cd2781507d3d2`,
unchanged.
**Tool:** Lean 4.33.1, the same toolchain as GL-FV1, kept as instructed.

> Every theorem is about the **Lean model** (`lean/S1/Model.lean`). **The model is unchanged since
> GL-FV1**: `Model.lean` and `Runner.lean` are byte-identical to `04d0bf74`. So the GL-FV1
> differential evidence still applies as it stands. Phase 0 added proof infrastructure, contracts
> and checks, not semantics. Labels: **[Proved]** means checked by the Lean kernel and re-checked
> as described in §4; **[Measured]**; **[Hypothesis]**.

## 1. Requirements and results

| Requirement | Result |
|---|---|
| Complete the outstanding GL-FV1 obligations (GL-FV1 §14.2) | **Done**, apart from the residuals listed in §8 |
| State and prove determinism explicitly | **[Proved]** `Determinism.lean`, 9 theorems (§2) |
| Contracts for all seven primitives and the supported HOST operations | **[Proved]** All 8 opcodes (the 7 primitives plus the harness HALT), and all 16 HOST operations (§3) |
| Strengthen the SWAP contract where necessary | **[Proved]** `swap_exact` gives the final value of every cell SWAP writes. It also exposed a fact the GL-FV0 description missed (§3.2). |
| >R and R> inverse, under appropriate preconditions | **[Proved]** `toR_fromR` and `fromR_toR` (§3.3) |
| General CALL/EXIT composition with explicit callee assumptions | **[Proved]** `call_exit_spec`, instantiated by `call_sq_spec` (§3.4) |
| Investigate an independent checker; install it; record provenance, version and limitations | **Done, with partial independence.** lean4lean, a second kernel implementation (§4.2), is installed and re-checks everything, including a fresh check of all 65,800 declarations. A negative control shows that both checkers reject a planted false theorem (§4). |
| Prepare statements, assumptions and evidence for DeepSeek | **Done** (`review/`, §5) |
| Keep model correctness, differential testing and C correctness apart | §6. The same table is in the review guide. |

**Additional work:** a **non-vacuity witness** (§3.5). A concrete 64-bit memory image satisfies every
hypothesis of `sumsq_spec`, and the theorem is applied to it. The same image runs identically on the
model and on the frozen C.

All 59 audited theorems depend only on `propext`, `Classical.choice` and `Quot.sound`. The sources
contain no `sorry`, `admit` or `native_decide`.

## 2. Determinism [Proved]

`step` and `exec` are Lean functions, so determinism holds by construction. It is now *stated*,
together with what makes it meaningful:

| Theorem | Statement |
|---|---|
| `step_deterministic`, `exec_deterministic` | one state has exactly one step outcome, and one n-step result (state or fault, with its event trace) |
| `Mem.ext_rd` | two memories with the same contents are equal |
| `step_congr`, `exec_congr` | **no hidden state**: the outcome depends only on the contents of memory |
| `After.and`, `After.unique` | every contract about a run speaks about the *same* final state; the state after n silent steps is unique |
| `exec_halted_stable`, `exec_faulted_stable` | once halted or faulted, more fuel changes nothing |

This is determinism *of the model*. Whether the compiled C is deterministic is not addressed. Only
defined programs were tested, and C's behaviour on UB, for example, is unconstrained.

## 3. Contracts

### 3.1 Every primitive and HOST operation (`Primitives.lean`) [Proved]

| Operation | Theorem | Form | Notes |
|---|---|---|---|
| LIT v | `lit_spec` (GL-FV1) | `After 1` | |
| DUP | `dup_spec` | `After 1` | |
| DROP | `drop_spec` | `After 1` | |
| @ | `fetch_spec` | `After 1` | requires `2 ≤ a < N`: excludes IP and SP only; RP and HP are allowed (*wording corrected in GL-FV2-R, F7*) |
| ! | `store_spec` | `After 1` | requires `2 ≤ a < N`: excludes IP and SP only; RP and HP are allowed (*wording corrected in GL-FV2-R, F7*) |
| 0BRANCH t | `zbranch_taken_spec` and `zbranch_not_taken_spec` | `After 1` | one theorem per branch |
| HOST id | below | | |
| HALT | `halt_spec` | `HaltsNow` | |
| unknown opcode | `badOpcode_spec` | exact fault | *corrected in GL-FV2-R (F1):* the kept state is C's final state, with IP past the opcode. The earlier "state kept, as C returns" was wrong for IP |
| ADD, SUB, MUL | `hostAdd_spec`, `hostSub_spec`, `hostMul_spec` | `After 1` | the result must fit |
| DIV, MOD | `hostDiv_spec`, `hostMod_spec` | `After 1` | C's truncating `tdiv` and `tmod`; b ≠ 0; for MOD, not MIN % −1 |
| EQ, NE, LT, GT, LE, GE | `hostEq_spec` … `hostGe_spec` | `After 1` | the result is 1 or 0 |
| NEG | `hostNeg_spec` | `After 1` | −v must fit |
| ALLOC | `hostAlloc_spec` | `After 1` | returns the old HP; HP := HP + n; no bound against the memory size, as in s1.c |
| PUTCHAR, PRINT | `hostPutchar_spec`, `hostPrint_spec` | `StepOut` (exact event) | |
| DUMP | `hostDump_spec` | `StepOut` (exact event) | |
| unknown host id | `hostBad_spec` | exact fault | C continues instead; deliberate, see GL-FV1 §3 |
| DIV or MOD by 0, ADD overflow | `hostDiv_zero`, `hostMod_zero`, `hostAdd_overflow` | exact fault | |

**Reuse:** the eleven two-operand HOST contracts are instances of one generic theorem,
`hostBin_spec`, which is parameterised by the operator. Each instance is about 3 lines.

### 3.2 SWAP, exactly (`swap_exact`) [Proved]

The final value of every cell SWAP may write is now stated:

- IP = p + 12, SP = sp;
- M[sp] = a and M[sp+1] = b;
- **M[8] = a, M[9] = b and M[sp−1] = 9.**

All other cells are unchanged.

**Finding:** GL-FV0 §7 said SWAP "clobbers exactly M[8] and M[9]". It *also* leaves its last internal
literal (9) in the cell just below the stack, SP−1. That cell is outside the live stack. Even so, a
caller that keeps a value below SP, for example a word that has just popped and intends to reuse the
cell, loses it. A concrete run of the executable model agrees: with SP = 16382, cell 16381 ends as 9
(`evidence/fv2-phase0/swap-concrete.log`). The informal
description was incomplete; the GL-FV1 frame was correct.

### 3.3 >R and R> are inverses [Proved, from contracts]

- `toR_fromR` (`>R R>`, which is ( x -- x )): restores SP, RP and M[sp] = x. It dirties SP−2, SP−1
  and RP−1, which now holds a copy of x.
- `fromR_toR` (`R> >R`, which is ( R: x -- x )): restores SP, RP and M[rp] = x. It dirties SP−3 to
  SP−1.

Both are proved by `After.seq` of the GL-FV1 contracts, without re-expansion.

**Question for review (§5):** "inverse" holds for the *live* stacks. The cells below them are not
restored.

### 3.4 General CALL/EXIT [Proved, from contracts]

`call_exit_spec` works for **any** callee. It takes the callee's contract as a hypothesis, with every
assumption explicit:

- **`hcallee`:** from IP = q, SP = sp, RP = rp−1, with a return address `ret` on top of R, and
  satisfying `Pre`, the callee runs `m` silent steps. It then **returns to `ret`**, **restores RP**,
  establishes `Post`, and writes only cells in `F`.
- **`hpre`:** `Pre` is not disturbed by CALL's own writes. It holds in any state that agrees with the
  caller outside CALL's footprint.

The conclusion is: `After (13 + m)` with IP = p + 21, RP restored and `Post`, where only CALL's
footprint and `F` change.

`call_sq_spec` derives CALL SQ from `call_exit_spec` and `sq_spec` alone. **Finding:** it needs
**sp + 2 ≤ rp**, one return-stack cell more than CALL alone, because SQ's EXIT needs room. The
contracts make this precondition visible. The hand-made composition inside GL-FV1's `sumsq_spec`
had it implicitly, through its stronger layout hypothesis.

### 3.5 Non-vacuity (`Witness.lean`) [Proved; and Measured]

A contract with contradictory hypotheses would be true but empty. `sumsqWitness_applies` builds a
concrete memory image for `c64`:

- SUMSQ at 256, calling SQ at 400;
- a = 3 and b = 4, with SP = 16382 and RP = 24576.

It proves that every hypothesis of `sumsq_spec` holds there, and so derives M[16383] = 25 after 61
steps.

It uses a general code loader, `Mem.load`, with lemmas `rd_load_out` and `codeAt_load`. Later phases
can reuse these.

`diff/witness_sumsq.sh` runs **the same image** on the executable model and on the frozen C under
-O0, -O2 and sanitizers. All agree, halting after 62 steps (61 plus the appended HALT), with
M[16383] = 25 (`evidence/fv2-phase0/witness-sumsq.log`). This run is **empirical**.

Only SUMSQ has a witness. Witnesses for the other contracts are left to reviewer question 10.

## 4. Proof rechecking: official kernel replay and a second kernel implementation

### 4.1 What was run [Measured]

| Check | What it is | Result |
|---|---|---|
| `lake build` | elaboration, then the C++ kernel | pass; clean build 43 s, peak 1.77 GB |
| `lean Audit.lean` | the axioms of 59 theorems | 45 use {propext, Classical.choice, Quot.sound}; 14 use {propext, Quot.sound} |
| `leanchecker --fresh S1.All` | **official kernel replay** (not independent), shipped with Lean 4.33.1. It replays every declaration of S1 *and all imports* through the C++ kernel. | pass; 56 s, 547 MB |
| `lean4lean S1` | **a second kernel implementation** (partial independence, §4.2); the S1 modules only, with imports assumed | pass; 1,870 declarations, 17.6 s, peak 3.3 GB |
| `lean4lean --fresh S1.All` | the second kernel, re-checking **every** import, Lean core included | pass; **65,800 declarations**, 95 s, 553 MB |
| **Negative control** | `NegCtl.bogus : False := True.intro`, inserted with `debug.skipKernelTC`, so the `.olean` holds a declaration the kernel never accepted. The **valid control** `NegCtlOk` is built the same way with a true declaration. | **Both checkers reject `NegCtl`**, with "declaration type mismatch … has type True but is expected to have type False". **Both accept `NegCtlOk`.** |

Reproduce everything with `checkers/build_lean4lean.sh` and then `checkers/run_checkers.sh`. All of
the above was rerun from a fresh copy of the committed files: 236 s, peak 3.35 GB
(`evidence/fv2-phase0/checkers.log`).

### 4.2 lean4lean: provenance, version and limitations

| | |
|---|---|
| Project | lean4lean, "Lean 4 kernel / 'external checker' written in Lean 4", by Mario Carneiro (`digama0`), Apache-2.0 |
| Source | `https://github.com/digama0/lean4lean`, commit `61ff34ddcc852e9cec61a73f3e688b6b2011b78e` (2026-11-21, "bump Lean toolchain to v4.33.0"). This is the last commit pinned to Lean 4.33; master is now at v4.36.0. |
| Dependency | Batteries `4488d40d070b9700d4d5a6aa342f0d40c31b2a2d` (v4.33.0), as pinned by lean4lean's manifest. The pin is verified by the build script. |
| Built with | our Lean 4.33.1 toolchain (pinned: v4.33.0). Only the `lean4lean` checker was built; its metatheory (`Lean4Lean.Theory`, `Lean4Lean.Verify`) was **not** built or used. |
| Binary | SHA-256 `b82418f9f50d8deaf0609b071a7b21ac7efe98cf48b4f879f284899c3d33d576` (this build; not reproducible bit for bit across machines) |
| Cost | build 38 s, peak 1.7 GB, 311 MB of disk in `~/.cache/agent-tmp/fv2chk.lScz` |

**Limitations, which matter for how much independence this gives:**

1. **It is not an independent design.** Its README says it is "derived directly from the C++ kernel
   implementation, and as such likely shares some implementation bugs with it (it's not really an
   independent implementation)". It gives independence from the C++ *code*, not from the kernel's
   *algorithms*.
2. **It shares Lean's front end and runtime.** It is compiled by the Lean compiler, runs on the Lean
   runtime, and reads `.olean` files through Lean's own deserialiser. A bug that corrupted
   declarations *before* checking would affect both checkers.
3. **Version mismatch.** It is pinned to Lean v4.33.0 but built and run with 4.33.1. It worked, and
   the negative control shows it still detects a bad declaration, but this combination is not the
   one upstream tested.
4. **Documented divergences** from the C++ kernel (`divergences.md`):
   - no support for `reduceBool` (not used here);
   - level normalisation is *more complete*, so it can accept things the C++ kernel rejects, never
     the other way round;
   - unsafe definitions are treated more strictly.
   None affects a proof here.
5. **Cosmetic:** on rejection it prints "PANIC … invalid environment extension" from its error
   printer, then the correct diagnosis. The exit status is correct.
6. **The negative control tests one failure mode only:** a declaration whose proof does not have its
   stated type. It does not show that either checker catches every possible kernel bug.

**Not installed:** nanoda (`ammkrn/nanoda_lib`, Rust, Apache-2.0) is a *separately written* kernel,
which would give more independence. It needs a Rust toolchain, which is not installed, and an
exporter. The `lean4export` tool was merged into Lean core only from v4.35.0, so for 4.33.1 a matching
older `lean4export` would have to be found and checked. This is listed as an open decision in the
GL-FV2 plan.

**What none of the checkers can catch:** a theorem that is *true but states the wrong thing*. That
is why the human-readable review in §5 matters.

## 5. Review package for DeepSeek (`review/`)

| File | Contents |
|---|---|
| `review/REVIEW-GUIDE.md` | the three kinds of claim; what to read; **14 specific questions** on model fidelity, statements, vacuity, evidence and the trusted base; how to recheck; how to report |
| `review/STATEMENTS.md` | all **116** theorem statements and the **45** definitions and section-hypothesis blocks they use, extracted *verbatim* from the checked sources, without proofs | *(GL-FV2-R, F12: 116 was the Phase 0 count; the current count, reconciled with the axiom audit, is in `review/REVIEW-RESPONSE.md` §D.2.)*
| `review/extract_statements.py` | regenerates `STATEMENTS.md` from the sources, so the review always matches the code |

The package has not been sent. Handing it to DeepSeek is your decision.

## 6. Three kinds of claim, kept apart

| | Model correctness (A) | Differential testing (B) | C implementation correctness (C) |
|---|---|---|---|
| Question | Do the theorems hold *of the model*? | Does the compiled frozen C behave like the model on tested programs? | Does `s1.c`, as compiled, behave like the model on *all* programs? |
| Evidence | Lean kernel; leanchecker; lean4lean; the negative control | GL-FV1 seeds 1–4 (38,767 programs with defined behaviour plus the 28 corpus programs, 0 disagreements); the SUMSQ witness run | **none** |
| Phase 0 change | 59 theorems now audited, and re-checked twice | none needed: the model is unchanged; one new witness run | none |

## 7. Measurements [Measured]

| File | Lines | Non-comment lines | Theorems | Clean check |
|---|---:|---:|---:|---:|
| `Determinism.lean` (new) | 94 | 51 | 9 | 0.3 s |
| `Primitives.lean` (new) | 338 | 261 | 30 | 6.5 s |
| `Laws.lean` (new) | 180 | 123 | 5 | 8.8 s |
| `Witness.lean` (new) | 98 | 68 | 4 | 0.5 s |
| `Exec.lean` (extended with 12 HOST equations and one rewrite lemma) | 294 (was 243) | 232 | 47 | 1.5 s |
| `Model.lean`, `Derived.lean`, `Compose.lean` | unchanged | | | 0.8 s, 24 s, 7.1 s |

- **Clean `lake build`:** 43.3 s wall time, 142 s CPU, peak 1.77 GB (GL-FV1: 30 s).
- **Per-primitive proof size:** 4–6 lines each by symbolic execution, or 2–3 lines as an instance of
  `hostBin_spec`.
- **Proofs from contracts:** the inverse theorems are about 20 lines each; `call_exit_spec` is 8 lines
  of proof.

## 8. What remains outstanding

1. **Trace-aware composition.** PUTCHAR, PRINT and DUMP have exact single-step contracts
   (`StepOut`). There is no `After`-style combinator yet for *sequences* that produce output, so
   printing words cannot be composed. This is needed before Phase 1 uses I/O.
2. **Fault contracts** exist only for the main cases: DIV/MOD by 0, ADD overflow, unknown opcode and
   unknown host id. Not yet stated:
   - SUB, MUL, NEG and ALLOC overflow;
   - DIV of MIN by −1;
   - MOD of MIN by −1;
   - out-of-bounds faults;
   - the four unsequenced cases.
   These are straightforward.
3. **Layout hypotheses are sufficient, not minimal.** For example, every contract assumes code at
   address ≥ 10. The GL-FV2 plan's region abstraction (Phase 0 item 5) was **not** done here. It is
   a design change better made together with Phase 1.
4. **Non-vacuity** is shown for SUMSQ only.
5. **Proof rechecking** has only partial independence (§4.2): genuinely independent proof checking has not been performed. nanoda is not installed.
6. **No human or second-agent review** of the statements has happened yet. The package is ready.

## 9. Resources

- **Peak memory:** 3.57 GB, during the full checker script with `lean4lean S1` running
  multi-threaded. Each heavy job ran one at a time; the lean4lean build and the fresh check ran under
  a watchdog (stop below 700 MB available), which never triggered. The lowest observed was 4.3 GB
  available.
- **New disk use:**
  - lean4lean: 311 MB in `~/.cache/agent-tmp/fv2chk.lScz`;
  - verification copies and the negative control: about 95 MB in the work directory;
  - D: still has 35 GB free.
