# Formal verification research (GL-FV0, GL-FV1)

This is research only. Nothing here is a production dependency, and nothing changes S1 or the runtime.

| Path | Contents |
|---|---|
| `GL-FV0-report.md` | Reconnaissance: Rattle, S1 and the options |
| `GL-FV1-report.md` | The formal model, proofs, differential testing and measurements |
| `GL-FV2-plan.md` | The proposed GL-FV2 plan: conditionals, loops, composition depth, context, AI reasoning (not started) |
| `evidence/fv1/` | GL-FV1 run summaries, sanitizer tables, the axiom audit, and hash manifests of raw results |
| `lean/S1/Model.lean` | The Lean model of frozen S1 (`s1-frozen-v1`) |
| `lean/S1/Exec.lean` | Run composition, frames and the symbolic-execution tactics |
| `lean/S1/Derived.lean` | Contracts for SWAP, >R, R>, R@, EXIT, BRANCH, LIT and CALL |
| `lean/S1/Compose.lean` | SQ, the HOST ADD contract, and SUMSQ proved from contracts |
| `lean/Runner.lean` | The executable model, `s1model`, used by the differential test |
| `lean/Audit.lean` | Prints each theorem's axioms |
| `lean/experiments/` | SUMSQ by full expansion (did not finish; see GL-FV1 §4) |
| `diff/` | Differential and sanitizer harness against the frozen C |

**Proofs are about the model, not about `s1.c`.** The model and the C are linked only by the
differential test.

## Reproduce

You need Lean 4.33.1 (`lean-toolchain`; core only, no Mathlib), a C17 compiler with UBSan and ASan,
Python 3 and Git.

```sh
cd research/formal-verification/lean
lake build                                    # model, runner and all proofs; fails on any proof error
LEAN_PATH=.lake/build/lib/lean lean Audit.lean   # expect only propext, Classical.choice, Quot.sound

cd ..
diff/run.sh /path/to/repo-clone "$(mktemp -d)" 1 20000
#  1. encodings: the frozen assembler's output compared with the Lean code lists
#  2. corpus:    every s1_run in tests.c, adversarial.c and claims.c, under O0, O2 and sanitizers
#  3. random:    SEED/COUNT generated programs; those with defined behaviour are compared with C
#  4. probe:     programs the model rejects, run on the sanitizer build
```

`run.sh` takes the frozen files from tag `s1-frozen-v1` and refuses to run if the tag is not
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

Measured on a 12-CPU WSL2 machine with 5.9 GB of RAM:

- `lake build` from clean: 30 s, with a peak of 1.8 GB.
- `run.sh` with 20,000 programs: about 50 s.

Do not run `lean/experiments/SumsqExpanded.lean` on a machine with less than about 8 GB free; it
reached 4.8 GB without finishing.
