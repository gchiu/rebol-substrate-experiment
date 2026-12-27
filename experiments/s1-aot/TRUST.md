# What is still trusted

The proofs (`FORMAL.md`) are about Lean definitions. This lists everything between them and a running Glon program that is not
proved, what would go wrong if it were false, and what speaks for it. "Tested" is never proof.

## Between S1 and the model

| Trusted | If false | Evidence |
|---|---|---|
| **The pinned Lean model is what `s1.c` does** | The proofs would be about another machine | `lean_diff.py`, frozen S1 and native code against the model; and one step from each of 3,490 states in the review below: the 2,436 with a meaning agree. `prove-blocks.sh` refuses any other model text |
| **What Lean adds to the model**: results wrap round (`Wrap.lean`), an unknown HOST id goes on (`fstep`) | The same | The same tests. The model itself is unchanged |
| **`step_frozen` in `s1_fast.c` is one turn of `s1.c`'s loop** | `careful()` would do something else than S1 | It is that text, except that it returns after one turn; `random_diff.py` compares with `s1.c` itself |

## Between the proofs and the C

| Trusted | If false | Evidence |
|---|---|---|
| **`s1_aot.c` follows `Runtime.lean`** | Blocks could run that no longer fit, or S1's state could differ | Read line by line by the author and in the review; `runtime_diff.py` on random programs; `runtime_apps.py` inside real ones |
| **The C text of a block means what `Blocks.lean` says**: 11 statements, 6 ends, and the macros `BEGIN`, `HAND_OVER`, `GO`, `GO_ANY`, `PLAIN`, `FREE`, `W_ADD` ... | Any block could be wrong | Reading; `random_diff.py` |
| **The interpreter touches no cell outside M** | Undefined in C | Reading: `STACKED`, and IP below MEM_CELLS - 1. For blocks this is proved (`Inside.lean`). `random_diff.py` has nothing mapped around M |
| **The C compiler and the processor** | Anything | Three compilers, -O0 to -O2, 32 and 64 bits |
| **`-fwrapv` is given** | Undefined overflow in `step_frozen`: ALLOC, DROP, and arithmetic that is handed over. Blocks and the interpreter do not need it | Glon's Makefile, `aot.sh`, `aot.py` and `evaluators.sh` give it. `cc-aot` passes on what it is given. Nothing in the C can check it |
| **Only `s1_run` and C between its calls write to M** | A block could change under way | True of Glon: one thread at a time runs S1. A signal handler or a second thread that stored into the code region would break it |

## The tools

| Trusted | If false | Evidence |
|---|---|---|
| **Lean's kernel**, version 4.33.1, and its three axioms | The proofs could be false | Pinned by hash (`MODEL-PIN`). `leanchecker` replays every proof in an empty environment, but it is the same kernel. No independent checker, such as nanoda, was run |
| **`Header.lean` runs as written** (Lean's interpreter; its string functions) | A false file could pass | It makes the whole file again from what it read and wants it equal, so a mistake in reading cannot pass; `check-header.py` |
| **The file that is compiled is the file that was checked** | The check says nothing | `aot.sh build --lean` does both on one file. **Without `--lean`, and with `evaluators.sh` or `cc-aot`, nothing is checked** |
| **The tests' own programs** | A difference could be missed | `check-mistakes.py`, `check-rules.py`, `check-header.py` put mistakes in and want them noticed |

## Not trusted

- The translator, in Glon or in Python: each file is compared. A file that Lean refuses may still be right, and one it accepts is.
- `code_dump.c` and the choice of images: a block runs only while its cells are in M, whatever they were made from.
- `aot.sh`'s verdict "current" and `s1_aot_status()`: they say how fast it is, never whether it is right.

## Not covered at all

- After S1 does something C gives no meaning (an access outside M, a division by 0), nothing is promised.
- Output is PUTCHAR, PRINT and DUMP. `s1.c`'s two error messages are in no theorem; `random_diff.py` compares them.
- Whether Glon, or a program in it, is right. This is only about running S1 code as S1 would.
- WebAssembly has not been tried.

## The review

On 25 December 2026 a second Claude, which had written none of it and was asked to doubt it, read the statements,
definitions and C. It found the theorems true to their statements and not vacuous, and no mistake in `s1_aot.c`. It
found these gaps around them, all closed since:

| Found | Now |
|---|---|
| `Header.lean` compared only the blocks: a macro put in front, or an octal number in `was[]`, passed | The whole file is made again and must be equal |
| A file with 64-bit numbers could be compiled for 32-bit cells, and then gave a wrong result | Such a file has an assertion, and Lean wants it there. No Glon build had done this |
| `prove-blocks.sh` reused its results if the model was changed later | It checks the model's hash every time and starts again if any source changed |
| Accesses outside M were invisible in Lean | `Inside.lean`: a block makes none |
| SP + 1 at the largest number: C wraps round, the model stopped | In `Wrap.lean` |
| That the file meets the theorem's condition was only read | `Header.inCode` is a proof, made for each file |
| `runtime_diff.py` did not compare output; some sentences here claimed too much | It does; corrected |

It was the same kind of reader as the author, so this is no substitute for a person who knows Lean.
