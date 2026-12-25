# A proof about the translator

**Result.** What `translate.py` writes for a block of S1 code does what the pinned Lean 4 model of frozen S1
does, for every block, any cell width and any size of memory. The translator itself need not be
trusted: each file it makes is compared with the translation that was proved.

    ./lean-setup.sh WORK                      the pinned model (MODEL-PIN), a few seconds
    ./prove-blocks.sh WORK OUT/blocks.h ...   checks the proof, then the files
    ./aot.py build RECIPE OUT --lean WORK     the same as part of a build

## How

| Step | File | |
|---|---|---|
| 1. The translation, written again in Lean, and what each C statement it writes means | `lean/Blocks.lean` | 11 kinds of statement, 6 ways out |
| 2. The proof that the two agree | `lean/BlocksProof.lean` | `block_correct` |
| 3. The comparison: takes the cells from a generated file, translates them with step 1, and wants the same C text, character by character | `lean/CheckBlocks.lean` | about 2 s for two files |

Verifying the Python would need a model of Python. Checking each output against a proved
translation gives the same assurance for the files that are used, and a mistake in `translate.py` stops
the build instead.

## What is proved

`block_correct`: take any state of the model with IP at the block and the block's cells in memory. Let C's M
be equal to it except in cells 0 and 1, which may be old, and let `sp` be the stack pointer. Then, whichever
way the block is left,

- the state it leaves, after `SYNC`, is the model's state after some number of steps, **all of M included**;
- it returns only where the model halts;
- it has written nothing in the code region, so every block that could run before still can.

Leaving by `HAND_OVER` is one of the ways. So before a division by 0, the smallest number divided by -1, an address
outside M, an access to a register's cell, a store into code, or an unknown opcode or HOST id, the frozen text is given
**exactly** the model's state, and does the rest itself.

Results of + - * and NEG that do not fit a cell wrap round, as `-fwrapv` makes C do. The pinned model stops
there; `lean/Wrap.lean` adds that one rule to it, unchanged otherwise (`wexec_eq`), and
`block_correct_exec` states the result against the model's own `exec`.

Lean reports the axioms it rests on: `propext`, `Classical.choice`, `Quot.sound`, the usual three. There is no
`sorry`. `prove-blocks.sh` fails if that ever changes.

## What is still trusted

| | Covered by |
|---|---|
| The model is what `s1.c` does | tests only (`lean_diff.py`) |
| The C text means what `Blocks.lean` says, and the compiler gets it right | reading; `random_diff.py` with GCC, Clang and both widths |
| `s1_aot.c`: comparing cells, dropping blocks, going from block to block, its own interpreter | `random_diff.py`, `check-mistakes.py` |
| That a run of many blocks is right | follows from the theorem block by block, if `s1_aot.c` does its part; not stated in Lean |
| That a block makes progress | not proved |
| Lean's kernel, and the program that reads the file (`CheckBlocks.lean` runs; it is not proved) | |

## What next would cost

Modelling `s1_aot.c`'s loop in Lean (the table of live blocks, `careful`, the comparison at the start)
and stating the theorem for a whole `s1_run` is the natural next step, and about as much
work again. Proving that `s1.c` or the compiled program is the model is a different kind of project:
it needs a semantics of C, such as CompCert's or CN's.
