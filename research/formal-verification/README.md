# Formal verification research (GL-FV0, GL-FV1, GL-FV2)

This is research only. Nothing here is a production dependency, and nothing changes S1 or the runtime.

**Checking terms.** `CHECKING-TERMS.md` defines them. The proofs are checked by Lean's kernel, replayed by the official
`leanchecker` (the same kernel code, so this is not independent), and re-checked by a second kernel implementation,
lean4lean, which gives only partial independence. **Genuinely independent proof checking has not been performed.**
DeepSeek has reviewed the theorem statements of Phases 0–2 (independent statement review); the
findings are answered in `review/REVIEW-RESPONSE.md` (GL-FV2-R), pending DeepSeek's confirmation.

| Path | Contents |
|---|---|
| `GL-FV0-report.md` | Reconnaissance: Rattle, S1 and the options |
| `GL-FV1-report.md` | The formal model, proofs, differential testing and measurements |
| `CHECKING-TERMS.md` | What kernel check, official kernel replay, second kernel implementation, genuinely independent checking and statement review each mean |
| `GL-FV2-plan.md` | The GL-FV2 plan: Phases 0–3 are done (Phase 3 provisional); Phase 4 needs separate authorisation |
| `GL-FV2-phase3-report.md` | Phase 3 (provisional): compositional scaling over depth 1–16 and fan-out 1–4; contract proof cost constant in depth, expansion capped at 65 steps; one-time vs reuse costs |
| `GL-FV2-phase4-proposal.md` | Phase 4 pilot design rev. 3, frozen candidate v1 (executed 2026-12-22; see the pilot report): 8 reasoning and 7 code-generation items, contracts vs source, Claude via subscription and DeepSeek off-peak (cap US$1), fixed scoring and stopping rules |
| `GL-FV2-phase4-pilot-report.md` | Phase 4 pilot results, opening with *What this experiment did and did not establish* (S1 instruction-level tasks, not the Glon language; no cross-language comparison): both models 58/60; contracts gave no accuracy gain and cost the same or more tokens (DeepSeek generation 3–5× more); gate not met; CLAMP wording defect reported; actual new spend $0 (DeepSeek $0.118 from the prepaid balance) |
| `evidence/fv2-p4/` | Phase 4 raw replies, usage, timings, frozen-scorer scores, balance records |
| `phase4-pilot/` | Phase 4 pilot materials: item builder, scorer, run scripts, fixed legend and semantics text, `frozen/` items and prompts, `FREEZE.sha256` |
| `GL-FV2-phase0-report.md` | Phase 0: determinism, every primitive and HOST contract, exact SWAP, >R/R> inverses, general CALL/EXIT, non-vacuity, official kernel replay and a second kernel (partial independence) |
| `GL-FV2-phase12-report.md` | Phases 1–2 (provisional, pending independent statement review): MAX, MIN, ABS, CLAMP, SUM, a loop calling SQ, output traces, faults, witnesses, expansion comparison and measurements |
| `review/` | The package for independent statement review: guide, every theorem statement verbatim, the extraction script, and `REVIEW-RESPONSE.md` (GL-FV2-R: every finding and question, with resolution and evidence) |
| `evidence/fv2-r/` | GL-FV2-R: build, axiom audit, witness coverage, checkers, matched expansion comparison, witness and regression runs |
| `checkers/` | Build lean4lean at the pinned commit; run every checker and the negative control |
| `evidence/fv2-p3/` | Phase 3: contract and expansion run logs (capped), measurements, axiom audit, corpus image 513 run |
| `lean/Scaling/`, `lean/scaling/` | Phase 3: generated scaling family (contract modules; the expansion proofs that were run), generator, capped runner, measurement script (not part of the S1 library) |
| `evidence/fv2-p12/` | Phases 1–2: checker logs, axiom audit, witness runs, expansion comparison, module timings and proof measures |
| `evidence/fv2-phase0/` | Checker logs, the axiom audit, the negative control, and the witness and SWAP runs |
| `evidence/fv1/` | GL-FV1 run summaries, sanitizer tables, the axiom audit, and hash manifests of raw results |
| `lean/expansion/` | Phases 1–2: instruction-level expansion proofs, standalone contract copies, the capped runner and the measurement script (not part of the library) |
| `lean/S1/Model.lean` | The Lean model of frozen S1 (`s1-frozen-v1`) |
| `lean/S1/Exec.lean` | Run composition, frames and the symbolic-execution tactics |
| `lean/S1/Derived.lean` | Contracts for SWAP, >R, R>, R@, EXIT, BRANCH, LIT and CALL |
| `lean/S1/Compose.lean` | SQ, the HOST ADD contract, and SUMSQ proved from contracts |
| `lean/S1/Determinism.lean` | Determinism, stated explicitly |
| `lean/S1/Primitives.lean` | A contract for every opcode and HOST operation, and the main fault cases |
| `lean/S1/Laws.lean` | Exact SWAP, the >R/R> inverses, general CALL/EXIT, and CALL SQ |
| `lean/S1/Witness.lean` | Non-vacuity: a concrete 64-bit image that satisfies SUMSQ's hypotheses |
| `lean/S1/Cond.lean` | MAX, MIN, ABS and CLAMP, with the branch in the step count |
| `lean/S1/Faults.lean` | Fault judgements and the ABS overflow |
| `lean/S1/Loop.lean` | SUM 1..n: loop invariant, exact count, overflow and n<0 faults |
| `lean/S1/LoopSq.lean` | Sum of squares by a loop that calls SQ through its contract |
| `lean/S1/Out.lean` | Output traces (`Runs`), a printing loop, and SUM then PRINT |
| `lean/S1/Witness2.lean` | Concrete witnesses for the Phases 1–2 contracts |
| `lean/S1/FaultsExact.lean` | GL-FV2-R: the exact fault judgement; SUM and SUMSQS faults with cause, iteration and exact step |
| `lean/S1/Witness3.lean` | GL-FV2-R: further witnesses (MIN, selector, SUM+PRINT, the exact faults, single-instruction contracts) and the badOpcode-state regression |
| `lean/S1/All.lean` | One module importing everything, for the single-module checker modes |
| `lean/Runner.lean` | The executable model, `s1model`, used by the differential test |
| `lean/Audit.lean` | Prints the axioms of every theorem of the library, listed from the Lean environment |
| `lean/Coverage.lean` | Witness coverage of every theorem, computed from proof terms |
| `lean/experiments/` | SUMSQ by full expansion (did not finish; see GL-FV1 §4) |
| `diff/` | Differential and sanitizer harness against the frozen C; `regress.sh` is the curated regression corpus (GL-FV2-R) |

**Proofs are about the model, not about `s1.c`.** The model and the C are linked only by the
differential test.

## Reproduce

You need Lean 4.33.1 (`lean-toolchain`; core only, no Mathlib), a C17 compiler with UBSan and ASan,
Python 3 and Git.

```sh
cd research/formal-verification/lean
lake build                                    # model, runner and all proofs; fails on any proof error
LEAN_PATH=.lake/build/lib/lean lean Audit.lean     # expect only propext, Classical.choice, Quot.sound
LEAN_PATH=.lake/build/lib/lean lean Coverage.lean  # witness coverage of every theorem

cd ..
diff/run.sh /path/to/repo-clone "$(mktemp -d)" 1 20000
diff/witness_sumsq.sh /path/to/repo-clone "$(mktemp -d)"   # the SUMSQ witness on the model and the C
diff/witness_fv2.sh /path/to/repo-clone "$(mktemp -d)"    # Phases 1-2 and GL-FV2-R witnesses, exact fault steps
diff/regress.sh /path/to/repo-clone "$(mktemp -d)"        # curated regression corpus (badOpcode state, rendering, boundaries)

checkers/build_lean4lean.sh "$(mktemp -d)"                # second kernel implementation, pinned (38 s, 1.7 GB); partial independence
checkers/run_checkers.sh /path/to/lean4lean               # all checkers plus the negative control (about 4 min, 3.4 GB peak)
#  1. encodings: the frozen assembler's output compared with the Lean code lists
#  2. corpus:    every s1_run in tests.c, adversarial.c and claims.c, under O0, O2 and sanitizers
#  3. random:    SEED/COUNT generated programs; those with defined behaviour are compared with C
#  4. probe:     programs the model rejects, run on the sanitizer build
```

`run.sh` takes the frozen files from tag `s1-frozen-v1` and refuses to run if the tag is not
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

Measured on a 12-CPU WSL2 machine with 5.9 GB of RAM:

- `lake build` from clean: 109 s, with a peak of 2.1 GB, after Phases 1–2 (Phase 0: 43 s and 1.8 GB; GL-FV1 alone: 30 s).
- `checkers/run_checkers.sh`: about 400 s, peaking at 4.8 GB. Watch available memory on a 6 GB machine.
- Do not run `lean/expansion/ExpClamp.lean` or `ExpSumBody.lean` without `expansion/run_compare.sh`'s memory cap. Each passed 3.5 GB without finishing.
- `run.sh` with 20,000 programs: about 50 s.

Do not run `lean/experiments/SumsqExpanded.lean` on a machine with less than about 8 GB free; it
reached 4.8 GB without finishing.
