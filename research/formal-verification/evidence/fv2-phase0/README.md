# GL-FV2 Phase 0 evidence

| File | Contents |
|---|---|
| `checkers.log` | `checkers/run_checkers.sh` run from a fresh copy of the committed files: build, axiom audit, `leanchecker --fresh`, lean4lean (modules and `--fresh`), negative control. Total 236 s, peak 3.35 GB. lean4lean's panic backtraces were removed (they come from its error printer). |
| `axiom-audit.txt` | `lean Audit.lean`: the axioms of all 59 audited theorems |
| `lean4lean-per-module.log` | lean4lean on each S1 module: declarations, time, peak memory |
| `negative-control.log` | both checkers on `NegCtl` (a planted false theorem; rejected) and `NegCtlOk` (the matched valid control; accepted), with the full diagnoses |
| `witness-sumsq.log` | `diff/witness_sumsq.sh`: the SUMSQ witness image on the model (and SHA-256 of the image and of every result file). The model and the frozen C under O0, O2 and sanitizers agree. |
| `swap-concrete.log` | SWAP on the model with concrete values: shows the cell below SP ends as 9 (Phase 0 report §3.2) |

The model (`Model.lean`, `Runner.lean`) is unchanged since GL-FV1, so `../fv1/` remains the
differential-test evidence.
