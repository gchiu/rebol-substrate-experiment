# Checking terms used in this research

All the reports use these terms with these meanings. The three proof-checking levels below are
**not** independent of each other in the same way. None of them amounts to genuinely independent
proof checking.

| Term | What it is | What it guards against | Independent of Lean's kernel? | Status |
|---|---|---|---|---|
| **Kernel check at build** | `lake build`: the elaborator produces proof terms, and Lean's C++ kernel checks each one as it is added | tactic and elaborator errors: a tactic cannot make the kernel accept a wrong proof | no: this *is* the kernel | done, every phase |
| **Official kernel replay** | `leanchecker` (`--fresh` includes every import), shipped with Lean 4.33.1. It reloads the compiled `.olean` files and passes every declaration through **the same C++ kernel code** again | declarations stored without a kernel check (`debug.skipKernelTC`, or a corrupted or altered `.olean`). The negative control shows it rejects a planted false theorem | **no**: same kernel code, same toolchain | done (Phase 0 onward) |
| **Second kernel implementation** | `lean4lean` (`--fresh` includes every import), pinned at `61ff34dd`. It is a separate kernel written in Lean 4 | bugs in the C++ kernel's *code* that lean4lean's code does not share | **partly**: different code, but the same design (its README calls it "not really an independent implementation"). It is compiled by the same Lean compiler, runs on the same runtime, and reads `.olean` files through Lean's own deserialiser | done (Phase 0 onward); limitations in `GL-FV2-phase0-report.md` §4.2 |
| **Genuinely independent proof checking** | a checker of separate design and separate implementation, which reads an exported proof format without Lean's runtime or deserialiser. Examples: nanoda through a matching exporter, or a checker in another system | shared design flaws, and shared front-end or deserialisation bugs | yes | **not performed.** nanoda is not installed (not authorised at this stage) |
| **Independent statement review** | someone other than the author (DeepSeek) checks that each theorem *statement* says what it is claimed to say, and that the model matches `s1.c` | true theorems that state the wrong thing; a model that differs from the C. No kernel can catch these | n/a: it does not check proofs | **done for Phases 0–2** by DeepSeek (`review/DEEPSEEK-REVIEW-2026-12-21.md`); findings answered in `review/REVIEW-RESPONSE.md` (GL-FV2-R); DeepSeek's confirmation of the response is **pending** |

## How to word claims

- Say "**checked by Lean's kernel and replayed by `leanchecker`**". Do not call the replay
  independent.
- Say "**re-checked by a second kernel implementation (lean4lean), with partial independence**".
  Do not call it a genuinely independent check.
- Say "**genuinely independent proof checking has not been performed**" until a checker of the kind
  in the fourth row has been run.
- Keep **statement review** separate from proof checking. Passing every checker says nothing about
  whether a statement is the right one.
- These levels concern the proofs **about the model**. None of them says anything about the C
  implementation, which is linked to the model only by differential testing.
