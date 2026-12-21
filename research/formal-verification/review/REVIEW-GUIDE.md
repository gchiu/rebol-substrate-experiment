# Independent review of the S1 formal model: guide for the reviewer

**Reviewer:** DeepSeek, or any agent that did not write these proofs.
**Author of the proofs:** Claude.
**Material:** branch `research/glon-formal-verification`, directory `research/formal-verification/`.
**Frozen subject:** `s1.c` and `s1.h` at tag `s1-frozen-v1` = `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

## What is claimed, and what is not

Three kinds of claim are kept separate. Please keep them separate in your review too.

| Kind | Claim | Established by | It does NOT establish |
|---|---|---|---|
| **A. Mathematical (model)** | Each theorem in `STATEMENTS.md` holds for the Lean model in `lean/S1/Model.lean` | the Lean kernel (`lake build`), `leanchecker` (a replay through the same kernel), and lean4lean (a second kernel implementation, derived from the first) | anything about the C program |
| **B. Empirical (model against C)** | The model and the compiled frozen C agree on memory, stdout and stderr | `diff/run.sh` (seeds 1–4: 28 corpus programs plus 38,767 random programs with defined behaviour) and `diff/witness_sumsq.sh` | that they agree on *all* programs, or under other compilers and targets |
| **C. C implementation correctness** | that `s1.c` as compiled behaves as the model | **nothing here.** This would need a C verification such as VST/CompCert (GL-FV0 §12) | n/a |

A review can find a fault in A without any fault in B, and the other way round. The most valuable
findings are **statements that are true but do not say what they are claimed to say.** The kernel
cannot catch those.

## What to read

1. `lean/S1/Model.lean`, in full: 290 lines. Compare it with `s1.c` (`git show s1-frozen-v1:s1.c`),
   especially `s1_run()`, `host()` and the `push`/`pop` macros.
2. `review/STATEMENTS.md`: every theorem statement and every definition the statements use,
   extracted verbatim from the sources (`review/extract_statements.py`).
3. `GL-FV1-report.md` §3 (the fault table) and §7 (assumptions).
4. `GL-FV2-phase0-report.md`: what Phase 0 added, and the measurements.

The proofs themselves (`lean/S1/*.lean`) need not be read to judge the statements. The kernel checks
them.

## Questions for the reviewer

Please answer each with **agree**, **disagree** (with a reason) or **cannot judge**.

**Model fidelity (A against the C text)**

1. Does `step` match one iteration of `s1_run`'s loop for every opcode, including the order of the
   `pop`s in `!` (address first, then value) and in the binary HOST operations (b first, then a)?
2. Is every C undefined-behaviour case a model `Fault`?
   - Are there UB cases the model treats as defined? Look at the `unsequenced` cases, which UBSan
     cannot detect.
   - Does the model treat any defined behaviour as a fault, apart from `badOpcode` and `badHost`, which
     are deliberate?
3. Do `Int.tdiv` and `Int.tmod` match C's `/` and `%` for every sign combination? Is `MIN % -1`
   correctly treated as undefined?
4. Is `badHost` stopping (where C continues) an acceptable modelling choice, given that it is
   documented?

**Statements (A)**

5. Determinism (`Determinism.lean`):
   - Do `step_congr` and `Mem.ext_rd` establish "no hidden state" in a meaningful sense?
   - Is anything missing, for example determinism of the *event trace*?
6. Primitive contracts (`Primitives.lean`):
   - Does each match the C operation?
   - The layout hypotheses (for example `10 ≤ p` and `p + 2 ≤ sp`) are sufficient, not necessary. Is
     any of them so strong that it hides a real behaviour?
7. Frames: a `Frame s s' fp` states an *upper bound* on what changed. `swap_exact` states the exact
   final values of every footprint cell. Is that strengthening correct and complete?
8. `toR_fromR` and `fromR_toR`: are the stated preconditions appropriate? Is "inverse" a fair name
   when scratch cells below the stack, and RP−1, are dirtied?
9. `call_exit_spec`:
   - Are the assumptions about the callee (`hcallee`, `hpre`) explicit and sufficient?
   - Is anything assumed implicitly? In particular, the callee must return to the address on R,
     restore RP, and not write CALL's code.
10. **Vacuity:** could any contract's hypotheses be unsatisfiable, which would make it trivially true?
    `Witness.lean` proves satisfiability for `sumsq_spec` only. Which other contracts would you want
    witnesses for?
11. The `fits` preconditions: are they placed on exactly the operations C performs on `intptr_t`?

**Evidence (B)**

12. Does the differential harness (`diff/`) test what it claims to? For example:
    - `wrap.c` captures the image at `s1_run` entry;
    - `compare.py` compares all memory cells;
    - only programs that are defined in the model are run in C.
13. Is the random program generator (`diff/gen_random.py`) biased in a way that leaves important
    behaviour untested?

**Trust**

14. Is the trusted base (GL-FV1 §8, and Phase 0 §4) complete?

## How to recheck independently

```sh
cd research/formal-verification/lean
lake build                                           # Lean 4.33.1, core only
LEAN_PATH=.lake/build/lib/lean lean Audit.lean       # expect only propext, Classical.choice, Quot.sound
lake env leanchecker --fresh S1.All                  # replay through the C++ kernel, imports included
# with lean4lean at 61ff34ddcc852e9cec61a73f3e688b6b2011b78e (see GL-FV2-phase0-report.md §4):
lake env /path/to/lean4lean S1                       # checks the S1 modules; imports are assumed
lake env /path/to/lean4lean --fresh S1.All           # also re-checks every import
cd .. && diff/run.sh /path/to/repo "$(mktemp -d)" 5 20000
diff/witness_sumsq.sh /path/to/repo "$(mktemp -d)"
```

## How to report

Write findings as a Markdown file, for example `review/DEEPSEEK-REVIEW-<date>.md`. For each finding
give the question number, the file and line, the classification (A, B or C), the severity (blocking,
significant or minor) and your reasoning. "No finding" answers are useful too: please record them.
