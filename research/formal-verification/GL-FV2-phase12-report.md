# GL-FV2 Phases 1 and 2: conditionals, loops, faults and output

**Status (2026-12-21): provisionally accepted.** Every theorem below was:

- checked by Lean's kernel;
- replayed by the official `leanchecker --fresh` (the same kernel code, so not independent);
- re-checked by `lean4lean --fresh`, a second kernel implementation with partial independence (§8).

**Genuinely independent proof checking has not been performed** (`CHECKING-TERMS.md`).

> **GL-FV2-R update (2026-12-21).** DeepSeek has reviewed the theorem statements
> (`review/DEEPSEEK-REVIEW-2026-12-21.md`, independent statement review). The findings are
> answered in `review/REVIEW-RESPONSE.md`, which supersedes this report where the two differ.
> In particular:
>
> - the badOpcode model state is corrected (F1);
> - SUMSQS and exact SUM fault theorems are proved (F2, F3);
> - "faults at step n" below means **within** n steps (`FaultsAt`; F3);
> - the witness claim in row 5 is corrected (F4);
> - the §9 expansion comparison is re-measured with matched obligations and budgets
>   (F10, `evidence/fv2-r/expansion-matched.log`).
>
> The remediation is provisional until DeepSeek confirms it.

**Base:** research branch `research/glon-formal-verification`, from `67e9ae5d` (Phase 0). Frozen
S1 `s1-frozen-v1` = `f90496c2` is unchanged. Toolchain: Lean 4.33.1, core library only. No new
toolchains were installed, and no paid APIs were used.

Labels are used as in GL-FV1:

- **[Proved]**: a theorem about the *Lean model* of S1;
- **[Tested]**: agreement between the model and the C implementation on concrete images;
- **[Measured]**: a resource figure from this machine.

No claim here is a proof about the C code (§7).

## 1. Requirements and results

| # | Requirement | Result |
|---|---|---|
| 1 | Conditional operations: max, abs, clamp | [Proved] `max_spec`, `min_spec`, `abs_spec`, `clamp_spec`, all exact, with the branch shown in the step count (§2) |
| 2 | Loops: sum 1..n and a loop that calls SQ | [Proved] `sum_spec` (result `tri n`) and `sumsqs_spec` (result `sqsum n`, with SQ called through its contract in every iteration) (§3) |
| 3 | Termination and correctness under explicit preconditions | [Proved] Each loop theorem is an `After k` statement: the run reaches the stated state after exactly k steps, without fault or halt. That is termination with an exact bound (§3) |
| 4 | Composition with output | [Proved] A `Runs n s trace Q` judgement whose traces concatenate under sequencing. Results: `countdown_spec` (a printing loop) and `sumPrint_spec` (SUM then PRINT) (§4) |
| 5 | Non-vacuity witnesses | [Proved] Concrete c64 states for MAX, ABS (and its fault), CLAMP, SUM, SUMSQS and COUNTDOWN; *corrected in GL-FV2-R (F4): MIN, the generic selector, SUM-with-PRINT and the fault theorems were not witnessed here; they are in `Witness3.lean`*. [Tested] The same images run on the model and on C at O0, O2 and with sanitizers (§5) |
| 6 | Boundaries and faults | [Proved] ABS of the most negative value faults. SUM faults when n<0 or when the total does not fit. [Not proved] faults for SUMSQS (§6); *proved in GL-FV2-R (`FaultsExact.lean`)* |
| 7 | Proof effort, context, build time, memory | [Measured] §9 and `evidence/fv2-p12/` |
| 8 | Contracts versus instruction-level expansion under a cap | [Measured] Expansion fits under the cap only for words with up to about 30 instructions. CLAMP and a single loop body exceed 3.5 GB (§10) |
| 9 | Inherent versus layout-induced complexity | [Measured] Between a third and a half of the text of a straight-line proof is layout work. Loop and composition proofs are mostly algorithmic (§11) |

The plan also listed `mul` by repeated addition. It was not done because it is not in the brief's
objectives, and SUM already exercises the same loop shape.

## 2. Conditionals [Proved]

`lean/S1/Cond.lean`.

- **The 0BRANCH design question from the plan.** Exact step counts survive case splits. Each
  contract states its count as an `if` over the same condition as the result. For example:

      max_spec : After (if a < b then 29 else 21) s (fun s' => … s'.rd (sp+1) = max a b …)

  Composition with `After.seq` needs no sum type and no existential count. The proof rewrites the
  `if` into sum form and chains through it. CLAMP's count is
  `9 + ((if x<lo then 29 else 21) + (9 + (if max x lo > hi then 29 else 21)))`.
- **`sel_spec`** is one proof, generic in the comparison: OVER OVER, a HOST comparison, 0BRANCH,
  then SWAP and DROP. MAX and MIN are instances of it with LT or GT. The proof is written once and
  reused.
- **`abs_spec`:** DUP, then LIT 0 and LT, then 0BRANCH, then NEG. Precondition `c.fits (-x)`.
  Result `(x.natAbs : Int)`. Count `if x < 0 then 5 else 4`.
- **`clamp_spec`** is composed from contracts only. It moves `hi` to the return stack, runs MAX,
  brings `hi` back, and runs MIN. Result: `min (max x lo) hi`.
  - `clamp_meaning` proves what this value means. When `lo ≤ hi`, the result lies in `[lo, hi]`
    and equals x when x is already in range.
  - When `lo > hi`, CLAMP returns `hi`. That is the `min (max x lo) hi` semantics, stated as such
    and not as "clamping".
- **Frame precision matters.** A first, looser footprint for the selector (`y ≤ 9`) covered RP, so
  CLAMP could no longer show that its return-stack cell survived MAX. The footprint was narrowed to
  `{0, 1, 8, 9, sp-2 … sp+1}`.

## 3. Loops: termination and correctness [Proved]

`lean/S1/Loop.lean` (SUM) and `lean/S1/LoopSq.lean` (SUMSQS).

- **Loop rule.** The proof is by induction on the remaining count k. It gives an invariant (`SumHead`:
  IP at the loop head, counter and accumulator cells, code intact) and an exact count:
  `sum_loop : After (27*k + 3)`.
  - The exact count gives termination with a bound, so no separate measure was needed.
  - Exact counts were kept, which answers the plan's design decision.
  - The bodies' counts are constant here. A body with data-dependent branching would need the
    `if`-sum form from §2, or a bound.
- **`sum_spec`:** for `n : Nat` with `c.fits (tri n)`, the code halts its loop after
  `(1+8) + (27n+3)` steps with `tri n` on the stack. `tri_closed` proves
  `2 · tri n = n(n+1)`.
- **`sumsqs_spec`:** the body calls SQ through `callCode`, and the proof uses SQ's GL-FV1 contract.
  It never expands SQ's instructions. Count `(1+8) + (61n+3)`; result `sqsum n`; `sqsum_closed`
  proves `6 · sqsum n = n(n+1)(2n+1)`.
  - The only arithmetic precondition is `c.fits (sqsum n)`. Every intermediate (k², the partial
    sums, the counter) is at most that, so this one condition implies all the others.
- **Preconditions.** The arithmetic precondition is a single `fits` on the final value. The rest
  is layout:
  - code below the data stack;
  - SQ placed after the loop;
  - a gap between SP and RP (`sp+2 ≤ rp`). The gap is needed because the return cell `rp-1` must not
    alias the accumulator.

## 4. Output [Proved]

`lean/S1/Out.lean`.

- **`Runs n s tr Q`** says: after n steps the run is still going, it has emitted exactly the trace
  `tr`, and the state satisfies Q.
- **`Runs.seq`:** traces concatenate. **`Runs.of_after`:** a silent `After` contract is a `Runs`
  contract with the empty trace. So every earlier contract composes with printing code unchanged.
- **`countdown_spec`** proves that a loop which PRINTs its counter emits exactly
  `downFrom k = [k, k-1, …, 1]` in `9k+3` steps.
- **`sumPrint_spec`** proves that SUM followed by PRINT emits exactly `[tri n]`.
- **Answer to the objective:** reasoning about output composes compositionally. The trace is part
  of the judgement, and sequencing appends traces. The cost was one new judgement and four lemmas.
  No contract had to be restated.

## 5. Non-vacuity witnesses

`lean/S1/Witness2.lean` [Proved]. For each new application-level contract there is a concrete c64
state, built from the same code lists, for which every precondition is proved. The contract is
then applied to that state (`*_applies`). This shows the preconditions are satisfiable together.

[Tested] `diff/witness_fv2.sh` builds the same states as S1 images from the Lean definitions,
through `diff/WitnessDump.lean`. It runs them on the model and on frozen S1 in C at O0, O2 and
with UBSan/ASan. The log is `evidence/fv2-p12/witness-fv2.log`.

| Image | Input | Model | Steps (theorem + HALT) | Result | C (O0, O2, san) |
|---|---|---|---:|---|---|
| MAX | a=3, b=7 | halt | 30 = 29+1 | 7 | identical |
| ABS | x=−5 | halt | 6 = 5+1 | 5 | identical |
| ABS | x=minC | fault: overflow | 5 | — | UBSan: "negation of -9223372036854775808 cannot be represented" (§6) |
| CLAMP | x=15, lo=0, hi=10 | halt | 69 | 10 | identical |
| SUM | n=4 | halt | 121 = 120+1 | 10 | identical |
| SUMSQS | n=3, SQ at 400 | halt | 196 = 195+1 | 14 | identical |
| COUNTDOWN | n=3 | halt | 31 = 30+1 | output `3\n2\n1\n` | identical |

The C result files are byte-identical across O0, O2 and the sanitizer build.

## 6. Arithmetic boundaries and faults

| Operation | Boundary | Behaviour | Status |
|---|---|---|---|
| ABS | x = minC (−2⁶³ on c64) | The model faults with `overflow` at NEG, step 5 (`abs_overflow`). `fits_neg_iff`: `-x` fits exactly when x ≠ minC | [Proved] |
| ABS in C | x = minC | Frozen S1 C computes `-x` on `intptr_t`, which is **undefined behaviour**. UBSan reports it. This image was run only on the sanitizer build, since a plain build has no defined result to compare | [Tested] |
| SUM | n < 0 | The counter falls through zero and the accumulator eventually overflows: `sum_neg` gives `∃ m, FaultsAt m s .overflow` | [Proved] |
| SUM | tri n does not fit | `sum_overflow`: `∃ m, FaultsAt m s .overflow` | [Proved] |
| SUMSQS | n<0 or sqsum n does not fit | The behaviour is expected to be the same as SUM. **Not proved** here; *proved in GL-FV2-R*: `sumsqs_overflow_exact`, `sumsqs_neg_exact` | *Resolved in GL-FV2-R* |
| CLAMP | lo > hi | Returns hi; the result is `min (max x lo) hi`, not a value in [lo, hi] | [Proved], semantics stated |
| MAX, MIN, CLAMP | any Int | No arithmetic beyond comparison; no fault possible | [Proved], no precondition |
| DIV, MOD | — | Not used by any Phase 1–2 word | Not applicable |

The ABS row is the same issue as the checked-arithmetic runtime robustness issue opened earlier
(#16 and #17). The model's semantics trap, but the C implementation's behaviour is undefined. The
model gives the intended semantics, not the C behaviour.

The fault theorems are existential in m, the step at which the fault happens. `FaultsAt m` means
"has faulted **within** m steps"; it is monotone in m, and does not state the exact step or the
cause. *GL-FV2-R (F3) adds `FaultsExactlyAt`, and SUM and SUMSQS theorems giving the cause, the
iteration and the exact step (`FaultsExact.lean`; `review/REVIEW-RESPONSE.md` §B).*

## 7. Three kinds of claim, kept apart

1. **[Proved] about the model.** Everything in §§2–6 marked [Proved]. It holds for the Lean
   definitions in `lean/S1/Model.lean`, which were written to follow `frozen/s1.c` at `f90496c2`.
2. **[Tested] model against C.** Seven concrete images agree exactly (§5), plus the GL-FV1 and
   Phase 0 differential corpora. This is evidence that the model matches the C code at those
   points. It is not a proof.
3. **Nothing is proved about the C code.** In particular, the ABS minC case shows that model and
   C *differ* where C has undefined behaviour.

## 8. Proof rechecking: kernel replay and a second kernel [Proved / Measured]

Terms as in `CHECKING-TERMS.md`. The replay uses the same kernel code. lean4lean is independent of that code but
not of its design, compiler, runtime or `.olean` reader. Neither is a genuinely independent check.

The log is `evidence/fv2-p12/checkers.log`. It was run on a fresh copy of the staged tree, with a
memory watchdog.

| Check | Result |
|---|---|
| `lake build` (elaboration, C++ kernel) | success |
| Axiom audit, 118 theorems (`Audit.lean`) | 89 use `[propext, Classical.choice, Quot.sound]`, 27 use `[propext, Quot.sound]`, 1 uses `[propext]`, 1 uses none. No `sorryAx`. No `sorry`, `native_decide` or `axiom` in the sources | *(GL-FV2-R, F12: this hand-listed audit covered 118 of the 200 extracted theorems; `Audit.lean` now audits every theorem, taken from the environment; `review/REVIEW-RESPONSE.md` §D.2.)*
| `leanchecker --fresh S1.All` (official kernel replay) | exit 0 |
| `lean4lean S1` (second kernel implementation) | exit 0, 2963 declarations. The slowest was `sq_pre._proof_1_65` at 1163 ms |
| `lean4lean --fresh S1.All` (second kernel implementation) | exit 0, 66,893 declarations, imports re-checked |
| Negative control (planted false theorem) | rejected by both checkers; the control file is accepted by both |
| Whole run | 402 s, peak 4.76 GB. The lowest available memory was 726 MB, against a watchdog threshold of 700 MB |

## 9. Proof effort [Measured]

These are per module, each checked alone with imports prebuilt (`evidence/fv2-p12/module-timings.txt`).

| Module | Lines | Non-comment | Theorems | Check time | Peak memory |
|---|---:|---:|---:|---:|---:|
| Cond | 326 | 282 | 12 | 16.5 s | 1.15 GB |
| Faults | 146 | 125 | 14 | 7.4 s | 0.68 GB |
| Loop | 466 | 407 | 24 | 5.7 s | 0.91 GB |
| LoopSq | 280 | 249 | 11 | 16.2 s | 1.97 GB |
| Out | 235 | 203 | 13 | 6.0 s | 1.10 GB |
| Witness2 | 175 | 147 | 10 | 0.8 s | 0.58 GB |

- A clean `lake build S1` of the whole library takes 109 s wall time (289 s CPU) and peaks at
  2.08 GB. For Phase 0 it was 43 s and 1.77 GB.
- One proof needed a larger elaboration budget. `sq_pre`, the 46 steps from the loop head to SQ's
  return, runs under `maxHeartbeats 1,000,000`, five times the default. Its many `omega` side goals
  take 1–2 s each.

**Context size.** `evidence/fv2-p12/proof-measures.md` gives, for each proof, the characters of
the contract statements it invokes. Tokens are estimated as characters/4; no tokenizer was used
(plan decision 5). The top-level theorems need little context:

| Top-level proof | Contracts used | Their statements (chars) | Code it covers (cells, own + called) |
|---|---:|---:|---:|
| `clamp_spec` | 4 | 1,666 (~416 tokens) | 114 |
| `sum_spec` | 2 | 624 (~156) | 58 |
| `sumsqs_spec` | 3 | 1,104 (~276) | 91 + 20 (SQ) |
| `sumPrint_spec` | 2 | 761 (~190) | 60 |
| `countdown_spec` | 2 | 448 (~112) | 16 |

The context does not grow with the code: the SUMSQS proof needs less context than CLAMP, though it
covers more code and runs for an unbounded number of steps. This is a small-sample indication for
the plan's main question (H1). It is not a test of it; that is Phase 3.

## 10. Contracts versus instruction-level expansion [Measured]

**Method.** Each expansion proof has the same statement as the library theorem, but its proof
unfolds all the code and symbolically executes every instruction with `s1_run`, using no word
contracts. Each contract proof was copied unchanged into a standalone file
(`expansion/gen_contract.py`) and timed the same way.

**Cap:** 600 s wall time and 3.5 GB resident (a watchdog stops the process), with `maxHeartbeats`
2,000,000 per expansion theorem (10× the default). Runs were one at a time
(`expansion/run_compare.sh`; log `evidence/fv2-p12/expansion-compare.log`).

| Word | Instructions on a path | Contract proof | Expansion proof |
|---|---:|---|---|
| (import only) | — | 0.3 s, 0.50 GB | — |
| ABS | 4–5 | 1.7 s, 0.63 GB | **ok**: 10.8 s, 0.75 GB |
| MAX (incl. `sel_spec`) | 21–29 | 3.9 s, 0.82 GB | **ok**: 139.5 s, 3.44 GB |
| CLAMP | 60–76 | 1.8 s, 0.62 GB | **memory cap** at 106 s (3.5 GB) |
| SUM body, one iteration | 27 | 3.9 s, 0.81 GB | **memory cap** at 77 s (3.5 GB) |
| SQ-loop body, one iteration | 61 | 14.6 s, 1.77 GB | not attempted (the 27-step body already exceeds the cap) |

**Findings.**

1. Expansion succeeds for a 5-instruction word but costs 36× the time of the contract proof at
   about 29 instructions. Above about 30 instructions it exceeds the cap.
   - The cost grows with the size of the symbolic memory term: each step adds a `wr` layer that
     later reads must see through.
   - This growth is in the proof engineering, not in the algorithm.
2. A whole loop cannot be expanded at all: its length depends on n. Some induction (an invariant)
   is unavoidable. Contracts then bound the cost of the body: the 27-step body passes as 4
   contract calls (`sum_pre`, `tail_mid`, `tail_post`).
3. Earlier failures were partly tactic configuration: the decision normalisation lemmas missing
   from the expansion attempt caused heartbeat timeouts. All runs reported above used the same
   tactic set as the library. The expansion figures are therefore for this framework's
   `s1_run`/`s1_post`. A better symbolic executor would move the threshold, but cannot remove the
   unbounded-loop limit in point 2.
4. An earlier failed watchdog version stopped one run. That run is recorded in the log and was
   repeated after the fix.

## 11. Inherent versus layout-induced complexity [Measured]

There are two separate measures (`evidence/fv2-p12/proof-measures.md`). The tables there list
every proof.

- **Hand tags.** While writing the straight-line proofs, each proof line was tagged `[layout]`
  (addresses, frames, code preservation) or `[algo]` (values, arithmetic, induction). These are
  reviewable judgements.
- **Automatic proxy.** The characters of proof text that are side goals closed by `omega`, frame
  rewrites (`f3 _ (by …)`), or code-preservation calls (`…_keep …`). This needs no judgement but
  over-counts slightly, because some `omega` goals are arithmetic.

| Kind of proof | Examples | Layout share (auto) | omega calls |
|---|---|---:|---:|
| Straight-line words, instruction by instruction | `sel_spec`, `abs_spec`, `clamp_spec` | 33–36% | 40–68 |
| Loop pieces with address work | `sum_pre`, `tail_mid`, `sq_pre`, `cd_body` | 43–48% | 30–64 |
| Loop bodies and loops composed from those pieces | `sum_body`, `sq_body`, `sum_loop`, `sq_loop` | 7–12% | 4–14 |
| Fault proofs | `sum_loop_neg`, `sum_sub_overflow` | 3–16% | 6–7 |

**Findings.**

- Layout work is concentrated in the proofs that touch instructions and addresses.
- Once those pieces have contracts, the induction and composition proofs are almost entirely
  algorithmic.
- Most of the hypotheses in the statements are about layout. `sumsqs_spec` has 7 layout
  hypotheses (code placement, SQ placement, stack and return-stack gaps), 3 state hypotheses and 2
  arithmetic ones. The algorithm itself needs only `c.fits (sqsum n)`.
- **This supports the plan's footprint proposal (§2, item 5):** a word declares its regions once,
  and composition checks them once.
- The layout preconditions are **sufficient, not minimal**. Several are generous (for example,
  code below the data stack) and were chosen to keep the side goals in `omega`'s reach.

## 12. Outstanding

These items were recorded at provisional acceptance (2026-12-21) and are also kept in
`GL-FV2-plan.md` §4a. Phases 3 and 4 wait for DeepSeek's statement review. No further
implementation is authorised.

- **Outstanding fault theorems:** SUMSQS (n<0, and sqsum n not fitting); exact fault steps for
  SUM. *Resolved in GL-FV2-R.*
- **Non-minimal layout preconditions:** §11.
- **CLAMP specification question:** total `min (max x lo) hi` semantics, or a `lo ≤ hi`
  precondition (§2; review question 15). *GL-FV2-R: total semantics kept, as Graham prefers;
  `lo > hi` gives `hi`; the interval guarantee requires `lo ≤ hi` (`clamp_meaning`).*
- **Genuinely independent proof checking** has not been performed (§8, `CHECKING-TERMS.md`).


1. **Independent review of the theorem statements by DeepSeek**, after GL-SAFETY1. The work stays
   provisional until then. Areas most worth checking:
   - whether `Runs` captures "emits exactly this trace";
   - whether CLAMP's stated semantics when `lo > hi` are acceptable;
   - whether the existential fault theorems are strong enough.
2. SUMSQS fault theorems: n<0, and sqsum n not fitting.
3. Exact fault steps, if they are wanted: they are existential at present.
4. Minimal layout preconditions; the footprint-declaration design from §11.
5. `mul` by repeated addition (in the plan, not in the brief).
6. The GL-FV1 and Phase 0 outstanding items still apply (`GL-FV2-phase0-report.md` §8).
7. Phases 3 and 4 have not started and need authorisation.

## 13. Resources

- Peak memory for any single step: 4.76 GB (the checker run, under a watchdog). WSL has 5.9 GB.
- Expansion runs were capped at 3.5 GB.
- All heavy jobs were run one at a time.
- Disk use is given in the commit summary.
