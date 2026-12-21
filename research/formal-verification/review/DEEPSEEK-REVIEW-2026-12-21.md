# Independent statement review: GL-FV2 Phases 0–2

**Reviewer:** DeepSeek (independent of the author)
**Date:** 2026-12-21
**Subject:** branch `research/glon-formal-verification` at commit
`9cd218149aed1109363f5b9564b7f1803ac5d8d4`.
**Frozen S1 compared:** `s1.c`/`s1.h` at tag `s1-frozen-v1`
(`f90496c26dc45c7a387d8fc8639cd2781507d3d2`).
**Review environment:** separate worktree `/var/tmp/glon-fv2-review`, branch
`research/glon-formal-verification-review`.

This is a review of the **meaning and adequacy of the theorem statements and
of the mathematical model**, not a re-check of the proofs. I did not modify the
model or any proof. I did not run Lean, `leanchecker`, `lean4lean` or the Lean
witness images (no Lean toolchain is installed in this review environment); the
kernel/replay results reported in the package are cited, not independently
reproduced here. I **did** independently:

- read the frozen `s1.c`/`s1.h` and all model/theorem/proof sources;
- run `review/extract_statements.py` and compare its output with
  `review/STATEMENTS.md` (byte-identical; 200 theorem entries currently
  extracted);
- build and run a one-line frozen-C probe for the `badOpcode` final state
  (`M[0]` became `257` after an unknown opcode at address 256, with stderr
  `s1: bad opcode 99 at 256`);
- inspect the committed evidence logs and report claims.

**Scope of claims.** I keep the three levels separate, as requested:
**(A)** statements about the Lean model, **(B)** empirical model-vs-C
evidence, and **(C)** correctness of `s1.c` as compiled. Nothing in this
review establishes (C). Genuinely independent proof checking is still absent,
as `CHECKING-TERMS.md` correctly states.

## Findings summary

| ID | Severity | Class | Question(s) | Finding |
|---|---|---|---|---|
| F1 | **Major** | A (model fidelity) | 1, 2, 4, 6, 12, 14 | `step` keeps the **pre-instruction** state for `badOpcode`; frozen C has already incremented `IP` before returning. `badOpcode_spec`, `Model.lean` comments and `GL-FV1-report.md` say the model keeps the state "as C returns"; that is false for `IP`. `Runner.lean` compensates, so the differential evidence still compares `badOpcode` correctly, but it hides this discrepancy. |
| F2 | **Major / unresolved** | A (statement coverage) | 17 | `sumsqs_spec` proves only the success case (`n ≥ 0`, `sqsum n` fits). There are **no fault theorems for SUMSQS** when `n < 0` or `sqsum n` does not fit; the loop's behaviour there is unproved (and could only be inferred by analogy with SUM). The report acknowledges this. |
| F3 | **Minor** | A (definition/prose) | 17 | `FaultsAt n s f := exec n s = .faulted f []` means "the run has already faulted with `f` within at most `n` steps, with no output", not "faults at step `n`". `FaultsAt` is monotone in `n`. The report's prose says "faults at step n"; exact-step claims are valid only when the theorem also contains an `After` prefix followed by a one-step fault (as in `abs_overflow` and the pinned `sum_add_overflow`/`sum_sub_overflow`), not from `FaultsAt n` alone. |
| F4 | **Minor** | A (non-vacuity evidence) | 10 | Witness coverage is incomplete and the report overstates it. `Witness2.lean` proves applicability for MAX, ABS, ABS-overflow, CLAMP, SUM, SUMSQS and COUNTDOWN, but does **not** prove a witness for `sumPrint_spec` (a Phase-2 contract), `min_spec`, the generic `sel_spec`, `over_spec`, or any SUM fault theorem. Phase 0 has a witness only for `sumsq_spec`. No theorem is thereby shown unsound; this is missing non-vacuity evidence. |
| F5 | **Minor / observation** | A (API semantics) | 15 | `clamp_spec` gives the total semantics `min (max x lo) hi`; when `lo > hi` it returns `hi` for every `x`. This matches the code, and `clamp_meaning` is correctly restricted to `lo ≤ hi`, but the name "CLAMP" and the intended contract should either add `lo ≤ hi` as a precondition or explicitly commit to the total `min(max...)` semantics. |
| F6 | **Minor / observation** | A (event abstraction) | 6, 16, 14 | `Runs` proves exactness of the **model event trace**, not literal C stdout/stderr bytes. `Event.putchar v`/`.print v` carry the unbounded raw `Int`; C's `(int)putchar`, `(long)printf` conversions and `long` width are implementation-defined (noted in `Model.lean`). `Runner.lean` supplies a platform-specific rendering. The report and `Runs` wording should keep this abstraction explicit when saying "emits exactly `tr`". |
| F7 | **Minor / observation** | A (preconditions) | 6, 18 | `fetch_spec`/`store_spec` say addresses outside the registers, but `2 ≤ a` permits `a = 2, 3` (RP and HP) and excludes the C-defined register-address cases `a = 0, 1` (which the simple postcondition cannot express because IP/SP change). The contract is sound and sufficient for normal disjoint layouts, but the prose is inaccurate and the restriction should be described as a layout/simplicity precondition, not "outside the registers". |
| F8 | **Observation / unresolved** | A (generality) | 2, 11, 14 | `Cfg` only requires `N < 2^(w-1)` and does not require `N ≥ 4`. For degenerate `N < 4`, register writes such as `s.wr 0 ...`, `s.wr 1 ...`, `s.wr 3 ...` are silently no-ops in the model's `Mem.wr`, whereas C would access out of bounds. This does not affect `c64` or normal memory profiles, but it weakens the claim that the model covers every `Cfg` literally. Also, model cells are unbounded `Int`, whereas C cells are `intptr_t`; model states with non-fitting stored values have no C counterpart (an over-approximation, not an unsoundness for real C states). |
| F9 | **Observation** | A (composition contract) | 9 | `call_exit_spec`'s `hpre` is stronger than merely "Pre holds after CALL": it requires Pre to hold in every state agreeing with `s` outside `callFp`, i.e. for arbitrary registers and arbitrary scratch/return-slot cells inside `callFp`. This is explicit and sufficient for `call_sq_spec`, but it prevents a callee contract from depending on any cell CALL overwrites and may limit reuse. The callee obligations themselves (return to `ret`, restore `rp`, `Post`, `Frame F`) are explicit. |
| F10 | **Observation** | A (measurement methodology) | 20 | The expansion comparison is not a fully controlled obligation/tactic comparison: contract files for MAX and SUM include additional helper-contract theorems (`sel_spec`; `sum_pre`/`tail_mid`/`tail_post`), the expansion theorems get `maxHeartbeats 2,000,000` while most contract copies use the default budget, and SQ-loop expansion was not attempted. The qualitative conclusion (expansion exceeds the resource cap above roughly 30 instructions) is credible; the reported ratios are not exact per-theorem comparisons. |
| F11 | **Observation / unresolved** | B (evidence/trust) | 12, 13, 14 | Differential evidence is sample-based: only model-`halt`/`badop` programs are compared to C, `badOpcode` is repaired by `Runner.lean` (F1), the random generator is biased toward short programs and fixed stack/return regions, and the empirical platform is one GCC/Linux/x86-64 configuration. The trusted base lists Lean/kernel, model text, C toolchain and harness, but not all platform/compiler/implementation-defined assumptions or the profile generator; genuinely independent proof checking is still absent. |
| F12 | **Observation** | documentation consistency | — | `STATEMENTS.md` now contains 200 theorem entries (generated from the current sources) while `GL-FV2-phase0-report.md` says "all 116 theorem statements" and `GL-FV2-phase12-report.md` says "118 theorems" audited by `Audit.lean` (indeed `Audit.lean` has 118 `#print axioms` lines). The difference is helper/auxiliary theorems, but the review package should state which count it means. |

**Critical findings:** none. **No theorem statement was found false, and no
contract was found to be unsatisfiable** for the intended c64/disjoint-layout
setting. The main issues are the `badOpcode` model-fidelity mismatch (F1), the
acknowledged SUMSQS fault-theorem gap (F2), and precision/documentation
limitations in fault-step definitions and evidence (F3–F12).

## Answers to the 20 review questions

### 1. Does `step` match one iteration of `s1_run`'s loop for every opcode, including pop order?

**Agree, with the F1 exception.** For the defined, non-bad-opcode paths, the
model matches the loop order:

- `!` (`exec1` case 4) does `pop()` into `a`, then `pop()` into `v`, then
  writes `M[a] = v`; C does `cell a = pop(); cell v = pop(); M[a] = v;`.
- Binary HOST operations call `binop`, which does `pop` into `b`, then `pop`
  into `a`, then `push(f a b)`; C does `cell b = pop(); cell a = pop();
  push(...)`.
- LIT/ZBRANCH/HOST read the inline operand through `operand`, which advances
  `IP` past the operand and returns `s.rd` before the write, matching
  `M[IP++]`; `step` advances `IP` past the opcode first, matching
  `cell op = M[IP++]`.
- The stack `push`/`pop` definitions mirror `M[--SP] = v` and `M[SP++]` with
  the unsequenced alias checks described below.

The exception is the **badOpcode fault payload**: C's `cell op = M[IP++]`
increments `IP` before the `switch`; on the default branch it prints and
returns with `M[0] = p + 1`. The model returns `.fault (.badOpcode op) (some s)`
where `s.rd 0 = p` (**F1**, independently verified by reading frozen `s1.c`
and running a frozen-C probe: unknown opcode 99 at address 256 leaves
`M[0] = 257` and prints `at 256`). The model's comment that no write has
happened yet / state is kept as C returns is incorrect for `IP`. `Runner.lean`
reconstructs the C state by writing `p+1` and formatting `at p`, so the
differential test masks the discrepancy.

### 2. Is every C undefined-behaviour case a model `Fault`? Any UB treated as defined? Any defined behaviour treated as a fault?

**Agree for c64 concrete states, with the caveats below.** I found no
additional C-UB case that the model treats as defined after checking the C
expressions:

- Out-of-bounds reads/writes/fetches/stack/operand accesses are checked
  (`inMem`) in `step`, `exec1`, `pop`, `push`, `operand`, `host` (including
  `HOST_DUMP`'s `M[SP]` read), and an out-of-range address becomes `oob`.
- Signed overflow is checked in ADD, SUB, MUL, NEG, ALLOC (`checkFit`), and
  DROP (`SP++`); DIV/MOD by zero and `MIN`/`-1` are faults; division's result
  range is checked.
- The unsequenced cases checked by the model are: `M[IP++]` with `IP = 0`
  (`step`), `pop` with `SP = 1`, `push` with new `SP = 1`, and LIT's
  `push(M[IP++])` with new `SP = 0` (where the `--SP`/store side effects and
  `IP++` collide). I re-derived the C17 expression `M[--SP] = M[IP++]` and
  `M[SP++]` cases; I did not identify another alias that the model misses.
  (UBSan cannot verify unsequenced cases, as the report says.)
- `PUTCHAR`/`PRINT` conversions outside `int`/`long` are implementation-defined,
  not C UB; the model records an abstract `Event` rather than faulting
  (**F6**). This is acceptable as an abstraction, but not a byte-level C model.

Defined behaviour is intentionally made a fault for `badOpcode` and `badHost`
(documented; see Q4), and `badOpcode`'s stored state is wrong as in **F1**.
The only other over-faulting risks are degenerate `Cfg` `N < 4` register
writes (**F8**); for c64 and the declared memory profiles they do not arise.

### 3. Do `Int.tdiv` and `Int.tmod` match C `/` and `%` for every sign combination? Is `MIN % -1` correctly undefined?

**Agree (deduction from Lean's `Int.tdiv`/`Int.tmod` semantics, not rerun in
Lean).** Lean's `tdiv`/`tmod` are truncating division/remainder (toward zero,
remainder has the dividend's sign), matching C17 `/` and `%` for all sign
combinations. The model checks `b = 0` first and checks `a = c.minC ∧ b = -1`
before `a.tmod b`, returning `.overflow`; this matches C's undefined
`MIN % -1` (and `MIN / -1` is caught by `checkFit (a.tdiv b)`, since the
mathematical quotient is `maxC + 1`). The model's fault label `overflow` for
`MIN % -1` is a reasonable classification of C UB.

### 4. Is `badHost` stopping acceptable given C continues?

**Agree as a deliberate, documented modeling choice, with the qualification
that it is a divergence from C, not a faithful step.** Treating an invalid
host id as a terminal fault makes invalid programs explicit and simplifies
proofs; `GL-FV1-report.md` §3 and `Model.lean` record that C prints a message
and continues. It is acceptable provided every use keeps this distinction
visible (the differential harness excludes model faults from direct C
equality and `ub_probe.py` records that C continues). The other model-defined
behaviour turned into a fault, `badOpcode`, is closer to C (C also stops) but
has the state mismatch **F1**.

### 5. Determinism: do `step_congr` and `Mem.ext_rd` establish "no hidden state"? Is event-trace determinism missing?

**Agree.** `Mem` is the only state type (`arr` plus a size proof); `Cfg` is a
fixed parameter; `step` is a Lean function. `Mem.ext_rd` proves memory
extensionality by reading every in-range cell, and `step_congr`/`exec_congr`
make the outcome depend only on memory contents; there is no hidden global
state. `exec_deterministic` quantifies over `Result c`, which contains the
accumulated `List Event` trace, so event-trace determinism is included even
though `step_deterministic` alone only speaks about one `Outcome` (whose
`.next` also contains `Option Event`). The statements correctly limit this to
the model; compiled C determinism/UB is not established.

### 6. Do the primitive contracts match the C operations? Are layout hypotheses so strong that they hide real behaviour?

**Agree in substance with the following qualifications.**

- DUP, DROP, fetch, store, both 0BRANCH branches, HALT, NEG, ALLOC, PUTCHAR,
  PRINT, DUMP, the binary HOST operations, and the fault contracts for ADD
  overflow, DIV/MOD zero, SUB/MUL/NEG overflow match the model's C operations
  and the corresponding C expressions. `HOST_DUMP` correctly records
  `IP = p + 2`, `SP`, `RP`, `HP` and `M[SP]`, and its frame is only cell 0.
- **F1** affects `badOpcode_spec`: its post-state is not C's post-state.
- **F6** affects PUTCHAR/PRINT event values: the events carry the raw `Int`,
  while C converts to `int`/`long` (implementation-defined outside the
  respective range); the model does not claim C byte output directly.
- **F7**: `fetch_spec` and `store_spec` say addresses outside the registers,
  but `2 ≤ a` allows RP/HP (cells 2 and 3) and excludes the defined
  self-referential cases `a = 0` or `1`. This is a sufficient simplification
  for normal disjoint layouts, not a claim about every legal C access.
- The `2 ≤ a`/`a < c.N` and stack/code layout bounds are sufficient, not
  necessary. They do not appear to hide an implementation defect; they
  exclude register/stack/code overlap cases where the simple postconditions
  would need alias-specific formulations.
- The many primitive **fault contracts not yet stated** (e.g. DIV `MIN/-1`,
  MOD `MIN/-1`, ALLOC overflow, out-of-bounds accesses, unsequenced cases) are
  honestly listed as outstanding in Phase 0 §8; their absence is not a false
  primitive contract, but a coverage gap.

### 7. Is `swap_exact` correct and complete?

**Agree.** `swapCode` is the frozen 12-cell `asm_swap` expansion. `swap_exact`
fixes `IP = p+12`, `SP = sp`, the exchanged stack cells `M[sp] = a`,
`M[sp+1] = b`, the scratch cells `M[8] = a`, `M[9] = b`, and the last literal
left at `M[sp-1] = 9`; its `Frame` says every other cell is unchanged. Those
are all the cells SWAP writes, so together with the frame this determines the
whole final memory for the specified inputs. The footprint is correctly
slightly wider than just `{8,9}` (as GL-FV0 found). No omission found.

### 8. Are the preconditions for `toR_fromR`/`fromR_toR` appropriate, and is "inverse" fair given dirtied cells?

**Agree with a naming caveat.** The preconditions ensure the code, stack
cells, return-stack cells and RP±1 accesses are in memory and disjoint
enough for the instructions (`p+28` layout, `sp`/`rp` bounds, `c.N`); they are
sufficient and intentionally not minimal. On the live stacks the pairs
restore `SP`, `RP` and the top value (`M[sp] = x` for `>R R>`, `M[rp] = x` for
`R> >R`). They do **not** restore state: the footprint explicitly includes
`RP-1` (holding `x` after `>R R>`) or `SP-3..SP-1` (scratch below the data
stack after `R> >R`). Thus "inverse" is fair only for the live stack
effect and stack pointers, as the theorem docstrings say; it is not a full
state inverse. Recommend retaining that qualification in the names/docs
(observation, not a soundness issue).

### 9. Are `call_exit_spec`'s assumptions explicit and sufficient? Anything implicit?

**Agree, with F9 on `hpre` strength.** All callee hypotheses are explicit:
`hcallee` quantifies over every state `t` with the callee entry registers,
return address `ret` on top of R and `Pre t`, and requires an `m`-step silent
run ending at `IP = ret`, `RP = rp`, `Post t'`, and `Frame t t' F`;
`hpre` says `Pre` holds for every state agreeing with `s` outside CALL's
footprint (`callFp`), so CALL's writes preserve the callee precondition.
`callFp` includes CALL's actual writes (registers, below-stack scratch and
`rp-1`). The conclusion composes those frames and returns control to `p+21`.
No implicit requirement is hidden, but `hpre` is stronger than a direct
post-CALL precondition: it forces `Pre` to survive arbitrary changes inside
`callFp` (including registers, scratch cells `sp-3..sp-1`, and the return
slot `rp-1`), so a callee contract cannot depend on any of those values
except through `hcallee`'s explicit `ret`. `call_sq_spec` satisfies this
because `Pre` mentions only SQ code and `x` at `sp`, outside `callFp`. Also
the theorem relies on `After m` forbidding output; it does not itself require
the callee's code to be preserved beyond what `Post`/`Frame F` encode.

### 10. Vacuity: could any contract's hypotheses be unsatisfiable? Which other contracts want witnesses?

**Agree that I found no unsatisfiable contract for c64, but non-vacuity
evidence is incomplete (F4).** The Phase-0 SUMSQ witness and `Witness2`'s
MAX, ABS, ABS-overflow, CLAMP, SUM, SUMSQS and COUNTDOWN witnesses provide
concrete c64 states satisfying the key hypotheses; `sumsWitness_applies` in
particular is a real non-vacuity check, not just a syntactic statement. I
would additionally want, and currently do not see, witnesses/applicability
theorems for:

- `sumPrint_spec` (Phase-2 contract; `Witness2` has no witness for it);
- `min_spec`, the generic `sel_spec`, and `over_spec` (a max witness does not
  directly instantiate `minCode` or generic `selCode`/id 9);
- `sum_overflow` and `sum_neg` hypotheses (especially a representable `n`
  with `¬ fits (tri n)`, and a negative `n`);
- all Phase-0 primitive and derived contracts other than SUMSQ (DUP, DROP,
  fetch, store, both branches, HALT, NEG, ALLOC, PUTCHAR, PRINT, DUMP, the
  comparison/arithmetic HOST cases, SUB/MUL/NEG/ALLOC overflow, DIV/MOD
  faults), `swap_exact`, `toR_fromR`/`fromR_toR`, and
  `call_exit_spec`/`call_sq_spec` (a concrete EXIT callee would suffice);
- the missing SUMSQS fault cases once stated.

The `Witness2` report claim "concrete c64 states for all seven new
contracts" should be corrected to name exactly the contracts witnessed.

### 11. Are `fits` preconditions placed on exactly the operations C performs on `intptr_t`?

**Agree for the result-producing operations, with modeling caveats.** For
C-representable operands, `checkFit`/`fits` bounds mirror C signed overflow
on ADD/SUB/MUL/NEG/ALLOC, DIV quotient range (`MIN/-1`), DROP's `SP++`, and
the model's range guards; MOD's definedness is exactly `b ≠ 0` and
`¬(a=minC ∧ b=-1)` (its result is automatically representable); IP/operand
increments are bounded by `inMem` and `N ≤ maxC`. Caveats: the contracts do
not explicitly assume `c.fits` on input memory cells or stored values, because
`Mem` cells are unbounded `Int`; therefore theorems quantify over extra
non-C states. For any genuine C state all cells are representable, so this is
an over-approximation rather than an invalid claim. Some C extreme-SP cases
can simultaneously be out-of-bounds and signed-overflow UB; the model chooses
one fault kind (`oob`/`unsequenced`) rather than distinguishing all C UB
labels. `fits_neg_iff` correctly isolates ABS at `minC`.

### 12. Does the differential harness test what it claims?

**Agree in its stated scope, with limits (and F1/F11).** `wrap.c` intercepts
`s1_run`, records the caller-visible image at entry and all final memory,
stdout and stderr; `Runner.lean` starts from the same `P` image and sets
`IP=start` (matching C's first statement in `s1_run`, even though `wrap.c`
dumps the pre-call IP cell), compares all memory cells and output bytes, and
`compare.py` restricts C equality checks to model `halt`/`badop` outcomes.
The `badOpcode` Runner special case deliberately reconstructs C's final
`IP+1` and diagnostic text, which masks F1. The harness does not test model
fault states against C (correctly, since they are UB or divergence), and
`ub_probe.py` only samples up to 200 faulting programs per fault kind rather
than proving classification. Evidence counts and logs are committed; I did
not rerun the Lean model or C differential campaigns here.

### 13. Is the random generator biased in a way that leaves important behaviour untested?

**Agree that it is biased, as any finite generator is.** `gen_random.py`
always starts at code 256 with SP=16384, RP=24576, HP=32768 (and zero IP
before Runner sets start), uses short programs (4–47 instructions), branch
targets confined to the code range, a fixed small operand distribution, and
only 3% deliberately invalid host ids. It does not systematically produce
adjacent/overlapping stack-code layouts, SP/RP at 0/1/2 or near register
cells, extreme `M[IP]`/SP patterns, deliberately crafted unsequenced alias
cases, every HOST op at every sign/extreme combination, or nonzero initial
registers beyond the fixed stack pointers. It is useful evidence but not
exhaustive; I recommend adding a curated adversarial corpus for stack/code
overlap, SP/RP boundaries, `IP=0/1`, all unsequenced forms, and each HOST
fault/success boundary, in addition to random generation. The report's own
limits section acknowledges sampling.

### 14. Is the trusted base complete?

**Partially agree.** The separation in `CHECKING-TERMS.md` and the reports is
excellent: kernel model proofs, replays/second-kernel partial independence,
differential C evidence, and C correctness are kept distinct. For the stated
model claims the trusted base includes the Lean kernel/axioms, the model text,
tools/compiler/runtime, C compiler/sanitizer/glibc and harness. It is not
complete for an unconditional portability/completeness claim: it does not list
all platform assumptions (two's-complement `intptr_t`, `int`/`long` widths,
`putchar`/`printf` conversion and output formatting), the profile generator
substitutions for non-constrained builds, or the exact test scripts/harness
as part of the visible trust boundary. `Runner.lean` is a trusted piece of
the empirical comparison and contains the `badOpcode` compensation (F1).
Genuinely independent proof checking is correctly stated as not performed.
The `STATEMENTS.md` count/doc counts drift is minor (F12).

### 15. Do `max_spec`, `min_spec`, `abs_spec`, `clamp_spec` say what MAX, MIN, ABS and CLAMP should mean? CLAMP when `lo > hi`?

**Agree for MAX/MIN/ABS; CLAMP is mathematically accurate but the API
semantics question remains (F5).** MAX/MIN return `max a b`/`min a b` with
exact conditional step counts matching the branch tests; ABS returns
`x.natAbs` under `fits (-x)` and faults at `minC`; `clamp_spec` returns
`min (max x lo) hi` for all inputs. When `lo > hi`, `max x lo ≥ lo > hi`, so
`min (max x lo) hi = hi` for every `x`; `clamp_meaning` only states the
interval/idempotence properties under `lo ≤ hi`, correctly. Whether total
`min-max` behavior is acceptable is a design decision: if CLAMP is meant as
"clamp into `[lo, hi]`", add `lo ≤ hi` to the precondition (or specify the
fault/error for invalid bounds); if the total function is intended, keep the
formula and document prominently that `lo > hi` returns `hi`. The current
statement is not false either way.

### 16. Does `Runs n s tr Q` capture exact trace/no-stop/then-Q? Does `Runs.seq` concatenate in order?

**Agree, at the model-event level (F6).** `Runs` matches `exec n s` only in
the `.running s' tr'` case with `tr' = tr` and `Q s'`; `.halted`/`.faulted`/
`tr' ≠ tr` are false, so it states: the run is still running after exactly
`n` steps, emitted exactly the event list `tr` in that prefix, and ends in a
state satisfying `Q`. `Runs.seq` uses `exec_add` and `Result.cons`, whose
definition prepends events; the resulting trace is `t1 ++ t2` in the right
order (first `Runs` events then second). `Runs.of_stepOut` correctly lifts a
single event step, and `sumPrint_spec` composes silent `sum_spec` with the
`.print` step. Caveat: `Event.putchar`/`.print` carry raw `Int` values, not
the exact bytes C writes; the exact-trace claim is exact for the model event
abstraction, and Runner's rendering is a platform-dependent empirical bridge.

### 17. Are the fault theorems strong enough? Are the missing SUM and sum-of-squares fault theorems a gap?

**Partially disagree with the report's "exact step" framing; the SUMSQS
fault gap is real (F2/F3).** `FaultsAt n s f` is monotone ("faulted within n
steps, no output"), not an exact-step predicate; as a consequence:

- `abs_overflow` does imply the exact 5-step fault **only in combination
  with** its `After (4 + 0)` prefix followed by `FaultsAt 1`; `FaultsAt`
  alone does not state exactness. Similarly `sum_add_overflow` and
  `sum_sub_overflow` are pinned to their prefixed operation, but the
  top-level theorems `sum_overflow` and `sum_neg` only assert
  `∃ m, FaultsAt m s .overflow`. They establish existence of an overflow
  fault with no output before it (adequate for total-correctness
  characterization and for ruling out nontermination), but give no step
  bound, no iteration number, and no distinction between ADD and SUB faults.
  If exact timing or cause is a requirement, prove `∃/exact m = f(n, acc, ...)`
  or strengthen the statement with prefix `After` + exact step.
- **SUMSQS** has no fault theorem at all: `sumsqs_spec` requires `n : Nat` and
  `c.fits (sqsum n)`; the `n < 0` and non-fitting-total cases are not
  classified (unlike SUM, where `sum_overflow` and `sum_neg` show overflow).
  This is an explicit outstanding item and should remain marked **unresolved**
  until proved.
- Also missing are fault contracts for several primitive/HOST cases
  (DIV `MIN/-1`, MOD `MIN/-1`, ALLOC overflow, out-of-bounds and unsequenced
  cases, SUB/MUL/NEG/ADD boundaries all exist now but ALLOC/DIV/MOD
  boundaries do not all have standalone theorems per Phase 0 §8), and `mul`
  by repeated addition from the plan is not done.

### 18. Are any layout preconditions stronger than needed in a way that hides a defect?

**Agree they are sufficient rather than minimal; I found no hidden defect for
the intended disjoint layout.** The contract bounds consistently place code
below data stack below return stack and reserve the scratch cells:
`p ≥ 10` protects cells 0..9; `p + len ≤ sp - k` protects code from the
lowest stack cell written; `sp + k ≤ rp` protects the return cell from live
data-stack cells; `CodeAt` plus frames keep code intact. More restrictive
examples are acceptable: `sumsq_spec` places SQ after SUMSQ (`p + 56 ≤ q`)
when SQ could be elsewhere if disjoint; `sum_spec`'s `p+58 ≤ sp-4` includes
the exact lowest written stack cell; `clampFp`/`sumsqFp` use `y ≤ 9` (a
half-line including negative cells) which is broader than the actually used
registers/scratch but harmless (it can only weaken the frame). These
preconditions exclude self-overlapping machine states outside the documented
memory layout; they do not hide an implementation defect within the claimed
layout. A declared region/footprint abstraction would make them less noisy
and was correctly left as future work.

### 19. Does the single arithmetic precondition `c.fits (sqsum n)` cover every intermediate value?

**Agree.** For `n : Nat`, `sqsum n` is a sum of nonnegative squares and
`0 ≤ sqsum k ≤ sqsum n` for `k ≤ n`; for `n ≥ 1`, `n² ≤ sqsum n` and
`n ≤ sqsum n`. `sq_loop`'s induction derives `fits (n * n)` (from
`n² ≤ acc + sqsum n` with `acc ≥ 0`), `fits (acc + n²)` (partial sum ≤ final
sum), and `fits (n - 1)` (nonnegative and ≤ `n²`) using
`Cfg.fits_of_between`; the counter/values are nonnegative. `n` itself is
therefore also within range whenever `sqsum n` fits. No separate intermediate
`fits` hypotheses are needed. The theorem does not explicitly state these
derived facts, but they are present in the proof; no gap found.

### 20. Is the expansion comparison fair; equivalent obligations/tactics/caps?

**Partially agree; the qualitative conclusion is credible, the comparison is
not perfectly matched (F10).** Top-level statements are the same for ABS,
CLAMP, MAX and SUM-body, and both sides run under the same 600 s/3.5 GB
resource script and use the same symbolic-execution tactic macros. But:

- `ConMax.lean` includes both `sel_spec_c` and `max_spec_c`, while
  `ExpMax.lean` proves only `max_exp` (the expansion contains the selector
  work internally); `ConSumBody.lean` bundles `sum_pre_c`, `tail_mid_c`,
  `tail_post_c`, and `sum_body_c`, while `ExpSumBody.lean` proves one
  `sum_body_exp` theorem. The contract timings consequently include
  additional reusable helper obligations not present as separate theorem
  statements on the expansion side.
- Expansion theorems use `set_option maxHeartbeats 2000000` (10× default),
  while contract copies mostly retain default heartbeat budgets (only
  `sq_pre` has 1,000,000), so tactic budgets are not identical.
- `ConSqBody` includes `sq_pre_c` + `sq_body_c`; expansion of SQ body was
  **not attempted** because the smaller 27-step body already hit the cap.
- Both sides import the full `S1` library, so import/elaboration context is
  comparable at baseline, though contract proofs depend on already-compiled
  contracts while expansion proofs unfold the model.

Even with these caveats, the expansion proof attempts genuinely unfold all
instructions with no word contracts, and the resource blow-up above roughly
30 instructions is a meaningful observation. For a publication-quality
comparison, measure matched theorem sets (e.g., the top-level theorem only or
both sides including equivalent helper lemmas), state and equalise
heartbeat/time/memory caps per theorem, and report failed/not-attempted cells
explicitly (as the report mostly does).

## Overall assessment

The Phases 0–2 reports largely say what they prove, and the model is a
careful, unusually explicit formalization of frozen S1. The main corrections
required before treating the statement review as closed are:

1. Fix or explicitly document **F1** (`badOpcode` model fault-state mismatch
   and the claim "as C returns"); this is a genuine model-fidelity defect in
   the model text, even though `Runner.lean` masks it in differential output.
2. Keep **F2/F3** visible as unresolved/outstanding: SUMSQS fault cases are
   unproved, and `FaultsAt`/SUM existential fault statements do not encode
   exact step counts or bounds despite some prose.
3. Correct witness claims/coverage (**F4**) and clarify event abstraction
   (**F6**), CLAMP total semantics (**F5**), and evidence/trusted-base limits
   (**F10–F12**).

None of these findings invalidates a Lean-checked theorem about the model;
they concern whether the statements meant by the prose are exactly the
statements proved and whether the model's claimed C correspondence is
complete. No proof or model file was modified by this review.
