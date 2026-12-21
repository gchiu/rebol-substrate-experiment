# GL-FV2-R: response to DeepSeek's independent statement review

Review: `review/DEEPSEEK-REVIEW-2026-12-21.md` on `research/glon-formal-verification-review`
at 8d8ab08 (reviewed tree: 9cd21814). This response is on `research/glon-formal-verification`.

Every finding (F1–F12) and every one of the 20 review questions has a row below. A row gives
the resolution, its evidence and what remains open. Tags, as in the reports:

- **[Proved]**: a Lean theorem about the model, checked by Lean's kernel.
- **[Tested]**: an empirical run against the frozen C.
- **[Documented]**: a correction or clarification of wording only.
- **[Open]**: not resolved here.

Checking terminology is as in `CHECKING-TERMS.md`. Nothing here is **genuinely independent
proof checking**; that has not been performed. DeepSeek's independent confirmation of this
response is still to come. Until then the remediation is provisional.

Frozen S1 is unchanged: `s1.c` and `s1.h` are byte-identical to tag `s1-frozen-v1`
(f90496c2), checked again at this commit (§E).

## Findings

| ID | Finding (review) | Resolution | Evidence | Remaining limitations |
|---|---|---|---|---|
| **F1** (major) | `badOpcode` kept the pre-increment state; `Runner.lean` compensated, hiding the difference. | **Model corrected.** `step` now returns C's final state, with IP past the opcode: `.fault (.badOpcode op) (some (s.wr 0 (ip+1)))`. `badOpcode_spec` states that state. `Runner.lean` no longer repairs anything: it reports the model's state and renders only C's message text (`at {IP-1}`, C's own expression). All other adapter transformations were rechecked (§A). [Proved] [Tested] | `lean/S1/Model.lean` `step`; `Primitives.lean` `badOpcode_spec`; `Witness3.lean` `badopWitness` (concrete: opcode 99 at 256 gives IP = 257, every other cell unchanged; axioms propext and Quot.sound only); `diff/regress.sh` images 101–111 (11 badop images, model expectations and exact agreement with C at O0, O2 and sanitizers). | `badopWitness` is the kernel-checked guard. The differential test alone would not have caught F1, because the Runner hid it; it now catches a regression, since the Runner no longer adjusts the state. |
| **F2** (major) | SUMSQS fault theorems missing. | **Proved**, with cause, iteration and exact fault step. `sumsqs_overflow_exact` covers `n : Nat` with `¬ fits (sqsum n)`. `sumsqs_neg_exact` covers `n < 0`. [Proved] [Tested] | `lean/S1/FaultsExact.lean`; witnesses `sumsqsOverflowWitness` (n = 2^32), `sumsqsNegWitness` (n = minC); `diff/witness_fv2.sh` images 14–16. | Whether SUMSQS's SUB fault can actually occur is not proved: the theorem keeps it as a disjunct (§B). |
| **F3** (minor) | `FaultsAt` is "faulted within n steps", not exact; the prose said "at step n". | **New exact judgement** `FaultsExactlyAt n s ip f`: the silent run reaches step n with IP = `ip`, and step n + 1 faults with `f`. Its consequences are proved: `FaultsAt.mono` (monotone), `.faultsAt` (gives `FaultsAt (n+1)`) and `.not_before` (no fault of any kind at k ≤ n). `FaultsAt`'s docstring now says "within". [Proved] [Documented] | `FaultsExact.lean`; `Faults.lean` docstring; phase 1–2 report §B. | The older theorems `sum_overflow` and `sum_neg` still state only `∃ m, FaultsAt m …`. They are kept and witnessed; the exact theorems supersede them. |
| **F4** (minor) | Witness gaps; "all seven" overstated. | **Coverage is now computed from proof terms.** `lean/Coverage.lean` marks every theorem as one of: W (a witness), D (applied directly to a concrete c64 state by a witness), T (used inside the proof of a witnessed theorem) or "–". Of 275 theorems: 57 are witnesses, 49 are applied directly (D), 137 are used transitively (T) and 32 are neither. 33 new witnesses (Witness3.lean) cover most contracts the review listed. *(Corrected after the confirmation review, R1: 14 of the contracts named in Q10 are T only, not D or W; W counts every theorem in a witness module, including helper lemmas. See §F.)* [Proved] [Documented] | `lean/S1/Witness3.lean`; `evidence/fv2-r/witness-coverage.txt`; phase 1–2 report §5. | T is indicative only: a lemma used inside a witnessed proof could be used on a branch the witness does not take. The theorems still marked "–" are listed in §D.4. None is a behavioural contract whose hypotheses could be vacuous. |
| **F5** (minor) | CLAMP's total semantics when `lo > hi`. | **Kept as decided:** `clamp_spec` gives `min (max x lo) hi` for all inputs. That is `hi` whenever `lo > hi`. The conventional interval guarantee (`lo ≤ CLAMP ≤ hi`, idempotence) is `clamp_meaning`, which requires `lo ≤ hi`. [Documented] | `Cond.lean` docstrings; phase 1–2 report §2. | A precondition `lo ≤ hi`, or a fault for `lo > hi`, would be an API change to CLAMP. It is not made; it is recorded as a design decision for Graham. |
| **F6** (minor) | `Runs` is exact at the model-event level, not at C bytes; PUTCHAR and PRINT events carry raw `Int`. | **Documented.** The output theorems are exact about the model's `Event` list. The bytes C writes are a platform rendering: `putchar((int)v)` as `v mod 256`, and `printf("%ld")` of `(long)v`. That rendering is implementation-defined outside `int`/`long`. The Runner's rendering is checked empirically at the extremes. [Documented] [Tested] | `diff/regress.sh` images 201–206 (PUTCHAR of −1, 321, MAX and MIN; PRINT of MIN, MAX, 0 and −1; DUMP with MIN), all agreeing with C; trusted-base list (§D.3). | No theorem relates events to bytes. A byte-level C semantics is outside the model. |
| **F7** (minor) | `fetch_spec`/`store_spec` prose said "outside the registers", but `2 ≤ a` allows RP and HP and excludes 0 and 1. | **Docstrings corrected:** `2 ≤ a < N`. Only IP and SP are excluded; RP, HP and the scratch cells are ordinary cells. C runs on RP and HP were added (605, 606); the Lean witnesses `fetchWitness`/`storeWitness` use address 100, not RP or HP *(corrected, R4; see §F)*. [Documented] [Proved] [Tested] | `Primitives.lean` docstrings; `fetchWitness`, `storeWitness`; `regress.sh` images 605–606 (@ of RP; ! to HP). | `a ∈ {0, 1}` is defined in C but not covered by these contracts. |
| **F8** (obs.) | `Cfg` allowed `N < 4`; cells are unbounded `Int`. | **`Cfg` now requires `10 ≤ N`** (field `hR`), so the register block and scratch cells exist in every configuration. Unbounded `Int` cells are documented as an over-approximation: theorems also quantify over states no C program can reach, which can only weaken them. [Proved] [Documented] | `Model.lean` (`Cfg.hR`, docstring); `c64` satisfies it by `decide`. | Representability of every cell is not part of `Mem`. A C-reachable-state predicate is future work. |
| **F9** (obs.) | `call_exit_spec`'s `hpre` is stronger than the post-CALL precondition. | **Documented** as a sufficient, deliberate restriction. The callee's precondition must survive arbitrary changes inside CALL's footprint (registers, scratch `sp-3..sp-1`, the return slot `rp-1`). It may depend on the return address only through `hcallee`'s explicit `ret`. `call_sq_spec` meets it. [Documented] | phase 1–2 report §D.2 note; `Laws.lean` docstring. | A weaker variant (`Pre` on the actual post-CALL state) is not proved. It would be needed for callees whose precondition mentions CALL's footprint. |
| **F10** (obs.) | The expansion comparison was not matched: helper theorems, heartbeats, SQ body not attempted. | **Re-measured, matched** (§D.1). Each word has two contract files: Top (the top-level theorem alone, using the library's helpers) and All (with every Phase 1–2 helper written for it). Every file runs at maxHeartbeats 2,000,000 per theorem, with the same 600 s / 3.5 GB cap, one at a time with nothing else running. The SQ-body expansion was attempted. [Tested] | `evidence/fv2-r/expansion-matched.log`; `lean/expansion/gen_contract.py`, `ExpSqBody.lean`. | One machine, one run per file: no variance is measured. Contracts from GL-FV1 and Phase 0 (DUP, SWAP, >R, CALL, the HOST operations) are pre-existing library on the contract side and are not re-timed. |
| **F11** (obs.) | Differential evidence is sample-based and the generator is biased; one platform; incomplete trusted base. | **Documented, and a curated adversarial corpus was added** (review Q13). It covers: IP at 0, 1, 2 and the last cell; HALT at the last cell; self-modifying code; stack overlapping code; SP inside the register block; @ and ! on RP and HP; selected HOST boundaries (ADD and SUB at MAX/MIN, MUL at 3037000499², DIV of MIN by 1 and 2, MOD of MIN by 1, C truncation of −7/2 and −7%2, NEG of MAX, ALLOC to exactly MAX; MIN/−1 and MIN%−1 as UB fault cases); and the four unsequenced forms *(corrected, R3: the fourth, LIT with SP = 1, image 513, was added after the confirmation review; MOD MIN 2 is not tested; see §F)*. The generator biases, the single platform and the trusted base are listed (§D.3). [Tested] [Documented] | `diff/regress_corpus.py`, `regress.sh`, `evidence/fv2-r/differential-fresh.log` (final corpus; the earlier `regress.log` is a partial run, R3), `evidence/fv2-p3/regress-513.log`. | Still sampling. Only one platform (GCC, glibc, Linux, x86-64). UBSan cannot detect unsequenced UB. |
| **F12** (obs.) | Statement counts disagreed (200, 116, 118). | **Reconciled.** `lean/Audit.lean` now takes its theorem list from the Lean environment. It audits every user-written public theorem of the `S1.*` modules, excluding internal names, private lemmas and structure proof fields. `review/extract_statements.py` extracts the same set. The two lists are compared name by name (§E). [Tested] | `evidence/fv2-r/axioms-audit.txt`, `review/STATEMENTS.md`, §E. | Old counts in the Phase 0 and Phase 1–2 reports were correct for their own tools and are kept as history, with a note. |

## Questions 1–20

| Q | Review answer (short) | Resolution | Evidence / remaining |
|---|---|---|---|
| 1 | Agree, except F1. | F1 fixed (above). | `badOpcode_spec`, `badopWitness`, regress 101–111. |
| 2 | Agree for c64; caveats F6 and F8. | F6 documented; F8: `Cfg.hR`. Further unsequenced forms added to the corpus (511 push onto SP; 512 @ with SP = 1). | `regress.log` §4: UBSan reports nothing for unsequenced forms, as expected. |
| 3 | Agree (by deduction). | Now also **tested** at the boundaries: −7/2 = −3, −7%2 = −1, MIN/1, MIN/2, MIN%1; MIN/−1 and MIN%−1 faults now have stated contracts (Q17). | regress 614–617, 504–505; `hostDiv_minNeg1`, `hostMod_minNeg1`. |
| 4 | Agree; it is a documented divergence. | Unchanged; still shown, not compared. | regress 401–402 (C prints "bad host id" and continues). |
| 5 | Agree. | No change. | — |
| 6 | Agree with qualifications (F1, F6, F7; missing primitive fault contracts). | F1, F6, F7 above. **New:** `hostDiv_overflow`, `hostDiv_minNeg1`, `hostMod_minNeg1`, `hostAlloc_overflow`. | `Faults.lean`; witnesses `hostDivMinWitness`, `hostModMinWitness`, `hostAllocOverflowWitness`. Out-of-bounds and unsequenced fault contracts remain unstated **[Open]**. |
| 7 | Agree. | Witness added. | `swapExactWitness`. |
| 8 | Agree, with a naming caveat. | **Documented:** "inverse" means the live stack effect and the pointers only. Both laws leave their footprint (`RP-1`, or `SP-3..SP-1`) changed, so they are not state inverses. Witnesses added. | `Laws.lean` docstrings; `toRFromRWitness`, `fromRToRWitness`. |
| 9 | Agree, with F9. | F9 documented. | — |
| 10 | No unsatisfiable contract found; witnesses incomplete (F4). | F4: coverage is computed; most contracts the review listed now have a direct witness (Witness3), but 14 are T only *(corrected, R1; §F)*. | `witness-coverage.txt`. |
| 11 | Agree, with caveats (unbounded cells; one fault kind per UB). | Documented under F8. | — |
| 12 | Agree in scope; F1 masked. | F1: the Runner no longer adjusts state. The adapter audit is in §A. | — |
| 13 | Biased; recommends a curated adversarial corpus. | Corpus added (F11). | `regress_corpus.py` 101–111, 201–206, 301–302, 401–402, 501–512, 601–619. |
| 14 | Partially agree: the trusted base is incomplete. | Listed in full (§D.3). | — |
| 15 | MAX, MIN and ABS agree; CLAMP is F5. | F5 kept as decided and documented. | — |
| 16 | Agree, at the model-event level (F6). | F6 documented. | — |
| 17 | Partly disagree with "exact step"; SUMSQS gap. | F2, F3: exact SUM and SUMSQS fault theorems with cause, iteration bound and exact step. Primitive DIV/MOD/ALLOC fault contracts added (Q6). | §B; `witness_fv2.sh` images 11–16: the model's exact step, and C's overflow operands, match each theorem's cause and iteration. `mul` by repeated addition is not done **[Open]**. |
| 18 | Sufficient, not minimal; no hidden defect. | Documented as non-minimal layout preconditions (as recorded at provisional acceptance). `y ≤ 9` in `clampFp` and `sumsqFp` is noted as harmless. | — |
| 19 | Agree. | No change. | — |
| 20 | Partially agree (F10). | Re-measured, matched (F10). | §D.1. |

## A. Model fidelity

**The fault.** C's `s1_run` reads `cell op = M[IP++]` before the `switch`. On an unknown opcode,
the default branch prints `bad opcode %ld at %ld` with `IP - 1` and returns, so C's final state
has IP = p + 1. The model now keeps exactly that state.

**The Runner** used to write `p + 1` into IP and print `at p`, compensating for the model. It
now passes the model's state through unchanged and computes `IP - 1` only to render the
message, as C does.

**Other adapter transformations, rechecked:**

| Adapter | What it does | Verdict |
|---|---|---|
| `Runner.lean` start | sets IP = start, as `s1_run`'s first statement does | faithful |
| `Runner.lean` rendering | PUTCHAR as `v mod 256`, PRINT as decimal, DUMP format | platform rendering of an event, not a state change; checked by regress 201–206 |
| `wrap.c` | records the entry image and the final memory, stdout and stderr; infers halt when `M[IP-1]` is HALT, else badop | inference checked by regress 301–302 (HALT at the last cell; HALT reached by a branch) |
| `compare.py` | compares only the model statuses C defines (halt, badop); not the step count, which C does not report | faithful to its stated scope |
| model faults | not compared with C (undefined behaviour), except as run separately on sanitizer builds | badHost is a documented divergence (Q4) |

The badOpcode repair was the only adapter step that changed state.

**Affected theorems and documents:**
- theorems: `badOpcode_spec` only; its statement changed, and its proof is unchanged and still checks;
- documents: the `Model.lean` comment, the Phase 0 report's table row and the GL-FV1 report's §3 row are corrected, with a dated note.

No other theorem mentions the kept fault state.

## B. Fault semantics

`FaultsExactlyAt n s ip f`: an `After n` run with no output reaches IP = `ip`, and the next step
faults with `f`. The fault is therefore the (n+1)-th step.

**SUM** (`sum_overflow_exact`, `sum_neg_exact`):
- The iteration j at which the fault happens is identified: every earlier iteration's
  arithmetic is representable (`SumIterOk`), and iteration j's is not.
- The cause is ADD (at p + 32) or SUB (at p + 50).
- The silent prefix is n = (1+8) + (27j + 12) steps for ADD, or (1+8) + (27j + 23) for SUB; the faulting step is n + 1 *(wording corrected, R2)*.
- Bounds: j < n when n ≥ 0; j ≤ −minC when n < 0.

**SUMSQS** (`sumsqs_overflow_exact`, `sumsqs_neg_exact`):
- The cause is MUL inside SQ (at q + 1), ADD (at p + 65), or SUB (at p + 83).
- The silent prefix is (1+8) + (61j + 17), (1+8) + (61j + 46), or (1+8) + (61j + 57) steps respectively; the faulting step is one more *(wording corrected, R2)*.
- For n ≥ 0 the SUB case is excluded.
- For n < 0 all three disjuncts are kept, with j ≤ maxC. SUB is not reachable in practice: when
  n − j reaches minC the MUL overflows first. That is not proved.

**Witnesses and differential evidence** (`diff/witness_fv2.sh`):

| Image | Input | Fault step (model) | C sanitizer (UB, operands) |
|---|---|---|---|
| 11 | SUM n = maxC | ADD, j = 1, step 49 | `MAX + (MAX−1)` |
| 12 | SUM n = minC | SUB, j = 0, step 33 | `MIN − 1` |
| 13 | SUM n = minC+1 | ADD, j = 1, step 49 | `(MIN+1) + MIN` |
| 14 | SUMSQS n = 2^32 | MUL, j = 0, step 27 | `2^32 * 2^32` |
| 15 | SUMSQS n = 3037000499 | ADD, j = 1, step 117 | `3037000499² + 3037000498²` |
| 16 | SUMSQS n = minC | MUL, j = 0, step 27 | `MIN * MIN` |

- The model's step counts are the theorems' exact steps.
- C's first sanitizer report names the same operation.
- C's operands are those of the same iteration j.
- C does not report a step count.

## D. Methodology

### D.1 Matched expansion comparison

Setup:
- `lean/expansion/run_compare.sh`, run once, one file at a time, with nothing else using Lean.
- Every file: maxHeartbeats 2,000,000 per theorem, a 600 s wall cap and a 3.5 GB resident cap
  (watchdog).
- Each file imports the full `S1` library. `Empty.lean` (import only) measures the baseline:
  0.28 s, 501 MB.
- "Top": the word's top-level theorem alone, with the library's (already checked) helpers.
  "All": the same file plus every Phase 1–2 helper written for that word, so helper
  construction and checking are counted. "Expansion": the same top-level statement, proved
  by symbolic execution of every instruction, with no word contracts.
- Log: `evidence/fv2-r/expansion-matched.log`. An earlier run was spoiled by a concurrent
  library rebuild and is kept, marked, as `expansion-matched-INTERRUPTED.log`; it is not used.

| Word (instructions) | Contract, Top | Contract, All (helpers) | Expansion |
|---|---|---|---|
| ABS (6) | 1.80 s, 654 MB | 2.05 s, 658 MB (no helpers) | 10.88 s, 758 MB |
| MAX (≤ 30) | 2.59 s, 526 MB | 13.11 s, 965 MB (OVER, SEL) | 139.61 s, 3453 MB |
| CLAMP (≤ 69) | 1.88 s, 610 MB | 18.92 s, 1074 MB (OVER, SEL, MAX, MIN) | **memory cap** at 113 s (3518 MB) |
| SUM body (27) | 0.59 s, 526 MB | 4.53 s, 792 MB (sum_pre, tail_mid, tail_post) | **memory cap** at 75 s (3516 MB) |
| SQ-loop body (61, SQ included) | 0.63 s, 538 MB | 18.02 s, 1858 MB (sq_pre, tail_mid, tail_post) | **memory cap** at 70 s (3506 MB); attempted for the first time |

Reading:
- With helpers counted and the budgets equal, every contract proof finishes within 19 s and
  1.9 GB.
- Expansion finishes for ABS (×5 the All time) and MAX (×11, near the memory cap).
- Expansion hits the 3.5 GB cap for every word of 27 or more instructions with a loop body or a
  nested selection.
- The conclusion of the Phase 1–2 report stands.

Corrections to the Phase 1–2 figures:
- Phase 1–2's "ConMax 3.87 s" mixed SEL and MAX at default heartbeats. The matched Top/All
  pair replaces it.
- SUM body's contract cost is 0.59 s on its own, and 4.53 s with its helpers. The Phase 1–2
  report gave 3.86 s for a bundle of both.

Limits:
- one machine, one run each, so no variance is measured;
- a capped expansion proves nothing: it is not known whether the script would have succeeded
  with more memory;
- the contract side relies on GL-FV1 and Phase 0 contracts (DUP, SWAP, >R, CALL, the HOST
  operations), which are not re-timed here. They were proved once for all words.

### D.2 Counts

| Count | Value | Source |
|---|---|---|
| Phase 0 report | 116 | the Phase 0 extraction (history) |
| Phase 1–2 STATEMENTS.md | 200 | extraction at 9cd21814 |
| Phase 1–2 axiom audit | 118 | a hand-written list in the old `Audit.lean`: 82 theorems were extracted but not audited (all checked by the kernel and the checkers, but their axioms were not printed) |
| **Now: extracted** | **275** | `review/STATEMENTS.md` |
| **Now: audited** | **275** | `evidence/fv2-r/axioms-audit.txt`, from the Lean environment |
| **Now: proved** | **275** | every one is checked by the kernel in the clean build (a failed proof fails the build), replayed by `leanchecker --fresh` and re-checked by `lean4lean --fresh` |

The extracted and audited lists are identical **name by name**, not merely equal in count.

By module:

| Module | Theorems | Module | Theorems |
|---|---|---|---|
| Model | 3 | Cond | 12 |
| Exec | 47 | Faults | 18 |
| Determinism | 9 | Loop | 24 |
| Primitives | 30 | LoopSq | 11 |
| Derived | 13 | Out | 13 |
| Compose | 5 | Witness2 | 10 |
| Laws | 5 | FaultsExact | 28 |
| Witness | 4 | Witness3 | 43 |

What is excluded from the counts:
- internal names: `_proof_n` auxiliaries and equation lemmas;
- the one private lemma, `fitsB_false`;
- structure proof fields: `Cfg.hN`, `Cfg.hw`, `Cfg.hR` and `Mem.size_eq`.

All of these are checked by the kernel through the theorems that use them.

### D.3 Trusted base and platform assumptions

**For [Proved] claims:**
- Lean 4.33.1's kernel and the axioms propext, Classical.choice and Quot.sound;
- the model text (`Model.lean`);
- Lean's compiler and runtime, for the build.

**For [Tested] claims:**
- the frozen C compiled by GCC with glibc on Linux x86-64;
- UBSan and ASan;
- `wrap.c`, `nowrap.c`, `rand_driver.c`, `Runner.lean` (rendering), `compare.py`,
  `regress_check.py`, `gen_random.py`, `regress_corpus.py` and `witness_fv2.py`;
- `WitnessDump.lean`, which prints the checked Lean code lists.

**Platform assumptions in the tested evidence:**
- `intptr_t` is 64-bit two's complement;
- `int` is 32-bit and `long` is 64-bit;
- `putchar((int)v)` writes `v mod 256`;
- `printf("%ld")` prints decimal;
- the out-of-range `(int)` conversion is GCC's modular conversion (implementation-defined).

**Not covered:**
- the memory-profile generator's substitutions for non-default builds; only the 65,536-cell
  default is tested;
- other compilers and other platforms.

**Generator biases (`gen_random.py`):**
- start at 256, with SP 16384, RP 24576 and HP 32768 fixed;
- 4–47 instructions;
- branch targets inside the code;
- a small operand distribution;
- 3% invalid host ids;
- no overlapping layouts and no register-adjacent stack pointers.

The curated corpus covers a part of this gap (F11).

### D.4 Theorems with no witness coverage

32 theorems have no witness, direct or transitive (`evidence/fv2-r/witness-coverage.txt`). None is a
contract about a program whose hypotheses could be vacuous. They fall into four groups:

1. **Rewriting and library lemmas** with no hypotheses, or only decidable side conditions, so
   they cannot be vacuous:
   - `dite_of_pos`, `dite_of_neg`;
   - the five `Except.*'` lemmas;
   - `n_sub_neg`, `n_add_neg`;
   - the `host_neg`, `host_alloc`, `host_putchar`, `host_print` and `host_dump` unfoldings;
   - `exitCode_length`, `exitCode_eq`, `clampCode_length`;
   - `fits_neg_iff`.
2. **Meta-theorems** that quantify over all states:
   - the nine Determinism theorems;
   - `After.one_of_stepOut`;
   - `FaultsAt.mono`, `FaultsExactlyAt.faultsAt`, `FaultsExactlyAt.not_before`.

   They are used by statements rather than by proofs. Their hypotheses are other judgements,
   whose instances the witnesses exhibit.
3. **`clamp_meaning`:** a pure arithmetic fact about `min`/`max` under `lo ≤ hi`, satisfiable
   by inspection (lo = hi = x = 0).
4. **Nothing else.**

*(Corrected, R1.)* Not every contract named in Q10 is D or W: 14 are T only (§F). None is shown vacuous.

## E. Verification

All in a **fresh copy of exactly the staged tree** (no `.lake`), run one at a time. The
checkers ran under a watchdog that would stop them below 700 MB available memory; it never
fired. Logs are in `evidence/fv2-r/`.

| Check | Result | Log |
|---|---|---|
| Clean `lake build S1 S1.All s1model` (kernel check at build) | success, 24 jobs; 115.5 s, peak 2.0 GB | `build.log`, `verify-run.log` |
| Axiom audit, every theorem | 275 theorems: 147 `[propext, Classical.choice, Quot.sound]`, 99 `[propext, Quot.sound]`, 5 `[propext]`, 24 none; **no `sorryAx`** | `axioms-audit.txt` |
| Witness coverage | witness 57, direct 49, transitive 137, none 32 | `witness-coverage.txt` |
| `leanchecker --fresh S1.All` (**official kernel replay**; not independent) | exit 0 | `checkers.log` |
| `lean4lean S1` (**second kernel implementation**; partial independence) | 3,401 declarations, exit 0 | `checkers.log` |
| `lean4lean --fresh S1.All` (every import re-checked) | 67,331 declarations, exit 0 | `checkers.log` |
| Negative control | the planted false theorem `NegCtl` is rejected by both (exit 1); `NegCtlOk` is accepted by both (exit 0) | `checkers.log` |
| Checker script resources | 319.5 s, peak 4.6 GB | `verify-run.log` |
| Encodings: frozen assembler against the Lean code lists | 9 of 9 match | `diff-run-seed1-full.log` |
| Frozen C corpus (`tests.c`, `adversarial.c`, `claims.c`) | agree (halt) 28, at O0, O2 and with sanitizers | `diff-run-seed1-full.log` |
| Random differential, seeds 1–4, 20,000 programs each | every C-defined program agrees at O0, O2 and with sanitizers: 11,922 + 12,004 + 11,895 + 11,941; no DISAGREE | `differential-fresh.log` |
| Witness images (`witness_fv2.sh`) | the model meets every theorem expectation, including the exact fault steps; 9 halting images agree with C (3 builds); the 7 fault images' sanitizer reports name the theorem's operation and iteration | `differential-fresh.log` |
| Regression corpus (`regress.sh`) | the model meets every expectation; 11 badop and 23 halt images agree with C (3 builds); divergent and UB images shown | `differential-fresh.log` |
| Frozen S1 | `s1.c` and `s1.h` at the branch root are byte-identical to `s1-frozen-v1` | checked at commit (see the commit's report) |

**Terminology.**
- The proofs are **checked by Lean's kernel and replayed by `leanchecker`**, which is not
  independent.
- They are **re-checked by a second kernel implementation (lean4lean), with partial
  independence**.
- **Genuinely independent proof checking has not been performed.**
- The statement review is DeepSeek's. Whether these resolutions are adequate awaits DeepSeek's
  confirmation.

Earlier runs in the working directory (`witness-fv2.log`, `regress.log`, made before the last
corpus additions) are kept. `differential-fresh.log` supersedes them.

## F. Corrections after DeepSeek's confirmation review (R1–R4)

The confirmation review (`11be58d9`, `DEEPSEEK-REVIEW-CONFIRMATION-2026-12-21.md`) found no
blocking defect and four minor reporting inaccuracies. They are corrected above, in place, and
summarised here. No theorem, model definition or proof changed.

- **R1, coverage labels.** `Coverage.lean` labels every theorem in `S1.Witness`, `S1.Witness2`
  and `S1.Witness3` as W, including helper lemmas (for example `Mem.rd_load_out`, `sumImg_rd`,
  `tri_maxC_not_fits`); "57 W" therefore counts theorems in witness modules, not 57 witnesses.
  The following contracts named in Q10 are **T only** (used inside a witnessed proof, never
  applied directly to a concrete state): `over_spec`, `dup_spec`, `drop_spec`,
  `zbranch_taken_spec`, `zbranch_not_taken_spec`, `branch_spec`, `hostNeg_spec`,
  `hostPrint_spec`, `hostLt_spec`, `hostSub_overflow`, `hostMul_overflow`, `hostNeg_overflow`,
  `call_exit_spec`, `call_sq_spec`. Being T is not evidence of vacuity (for instance `sel_spec`'s
  proof applies `over_spec` unconditionally on the concrete `selWitness` state), but the earlier
  claim that every Q10 contract is D or W was wrong. Adding direct witnesses for them was not
  undertaken (scope).
- **R2, fault-step wording.** `FaultsExactlyAt n` means n silent steps, then the fault at step
  n + 1. The §B formulas give n; the faulting step is one more. The witness table's steps
  (49, 33, 27, 117) were already the faulting steps.
- **R3, corpus claims.** The corpus covered three of the model's four unsequenced forms; the
  fourth, LIT with SP = 1 (push target cell 0, IP), is now image **513** in
  `diff/regress_corpus.py`; the model faults `unsequenced` as expected; C's result is UB and is
  not compared. UBSan cannot see the unsequenced write itself; the sanitizer build later stops
  with an out-of-bounds index −1, a downstream effect of the corrupted IP. The full corpus
  passes again (34/34 defined images agree at O0, O2 and with sanitizers;
  `evidence/fv2-p3/regress-513.log`). "Every HOST success boundary" is
  replaced by the list actually tested; MOD of MIN by 2 is not tested, and MIN % −1 is a UB
  fault case, not a success boundary. The final corpus evidence is `differential-fresh.log`;
  `regress.log` is an earlier partial run.
- **R4, RP/HP witnesses.** `fetchWitness` and `storeWitness` use address 100. RP and HP are
  exercised by the C runs 605 (`@` of RP) and 606 (`!` to HP); the contracts allow them by
  their `2 ≤ a < N` hypothesis.
- **R5** (CLAMP status wording) is recorded but not changed, being outside the authorised scope:
  the technical position is total semantics, as Graham prefers.
