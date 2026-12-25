# Proofs about the AOT backend

**Result.** Two things are proved in Lean 4, against the pinned model of frozen S1, for any cell width and any
size of memory:

1. **A block**: what `translate.py` writes for a block of S1 code does what S1 does.
2. **A run**: `s1_run`'s rules for choosing blocks, dropping them when code changes, and interpreting the rest do
   what S1 does, whatever a program does to its own code and whatever C does to memory between runs.

The translator need not be trusted: each file it makes is compared with the translation that was proved. That the C
text of `s1_aot.c` follows the rules of the second proof is **tested, not proved**.

    ./lean-setup.sh WORK                      the pinned model (MODEL-PIN), a few seconds
    ./prove-blocks.sh WORK OUT/blocks.h ...   checks both proofs (15 s), then the files
    ./runtime_diff.py WORK 1000 700           compares the rules with s1_aot.c, turn by turn (1 to 2 min)
    ./check-rules.py WORK                     12 wrong rules, none of which may have a proof (1 min)
    ./aot.py build RECIPE OUT --lean WORK     the first two as part of a build

# 1. A block

## How

| Step | File | |
|---|---|---|
| 1. The translation, written again in Lean, and what each C statement it writes means | `lean/Blocks.lean` | 11 kinds of statement, 6 ways out |
| 2. The proof that the two agree | `lean/BlocksProof.lean` | `block_correct` |
| 3. The comparison: takes the cells from a generated file, translates them with step 1, and wants the same C text, character by character | `lean/Header.lean`, `lean/CheckBlocks.lean` | about 2 s for two files |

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

A block that is left without `HAND_OVER` has done at least one instruction.

# 2. A run

| Step | File | |
|---|---|---|
| 1. The rules of `s1_aot.c`, under its names: `look_again`, `wrote`, `careful`, the comparison at the start, the interpreter, and the jumps between them | `lean/Runtime.lean` | `turn`: one block, one interpreted instruction or one frozen turn |
| 2. The proof | `lean/RuntimeProof.lean` | `s1_run_correct`, `s1_run_complete` |
| 3. The comparison with the C: a copy of `s1_aot.c` says at every turn where it is, IP, SP and a hash of `native[]` and `covered[]`, at the end a hash of M, and the Lean rules say the same | `runtime_diff.py`, `lean/TraceRuntime.lean` | `results/runtime.txt` |

## What is proved

Take any blocks that lie in the code region, tables as any earlier run left them, and **any** memory.

- `s1_run_correct`: if `s1_run` is still running after k turns, S1 comes to the same machine, all of M included, with the
  same output, after k or more instructions. If it has stopped, S1 stops in the same way, with the same machine and output.
- `s1_run_complete`: where S1 stops, `s1_run` stops too. So neither runs for ever while the other does not.
- The tables it leaves are fit for the next run (`Table`), and `fresh_table` says the same of the first
  `look_again`. So the two hold for every call of `s1_run`, one after another, with anything written to M in between.

S1 here is the model with `Wrap.lean`'s rule and one more that `s1.c` defines and the model leaves out: after an unknown
HOST id it goes on (`fstep`). "Stops" is HALT, an unknown opcode, or one of the model's faults: an access outside M, a division by 0 and the like, where C
gives no meaning. The proof says that both get there from the same machine, and nothing about what follows.

## Why it holds

Three facts, true at the start of every turn:

1. A live block's cells are in M. Only `careful()` can change that, and of the code region a frozen turn can write four
   cells at most: the one M[SP] names, and SP-1, SP and SP+1 (`fstep_inv`). `careful()` looks at these, or at
   everything if SP was in the registers or outside M.
2. `covered[a]` is no less than the number of live blocks over `a`. So `wrote` may return at once when it is 0.
3. A live block's cells are also those in `seen`. So if the code region equals `seen` when `s1_run` starts, C has changed
   nothing that matters.

`GO(n, a)` and `GO_ANY(a)` are both right wherever `translate.py` puts them: the proof leaves the choice open.

## What it found

No mistake in `s1_aot.c`: it is unchanged. Two limits that had to hold are now checked in every file: at most 65,535 blocks,
because the tables have 16 bits (`translate.py` already refused more), and no empty block.

`check-rules.py` puts 12 wrong rules into the Lean text, such as `SP < CODE_END` for `SP <= CODE_END` or
a store's target not looked at. None has a proof. Put into the C, forgetting any one of the three cells around SP, or writing
`<` there, is noticed by `runtime_diff.py`, but takes a few hundred programs: the stack must end exactly where the code does.

# What both rest on

Lean reports the axioms: `propext`, `Classical.choice`, `Quot.sound`, the usual three. There is no `sorry`.
`prove-blocks.sh` fails if that ever changes.

| Still trusted | Covered by |
|---|---|
| The model is what `s1.c` does | tests only (`lean_diff.py`) |
| `s1_aot.c` follows `Runtime.lean` | reading; `runtime_diff.py`: 4,652 runs, 115,724 turns, 0 differ, in three builds; `random_diff.py`, `check-mistakes.py` |
| The C text of a block means what `Blocks.lean` says, and the compiler gets it right | reading; `random_diff.py` with GCC, Clang and both widths |
| Lean's kernel, and the programs that read files (`Header.lean` runs; its reading is not proved) | |
| The report on stale translations (`s1_aot_status`) | `check-stale.py`. It decides nothing about what runs |

`runtime_diff.py` uses small random programs. It has not been run on the evaluator with its 930 blocks.

# What next would cost

What is left is C itself: proving that `s1.c` is the model, or that `s1_aot.c` follows `Runtime.lean`, needs a semantics of
C, such as CompCert's, CN's or VST's. The rules are now written down one by one, about 200 lines, so `s1_aot.c`'s
side is small: the functions `look_again`, `wrote` and `careful` would be the place to start.
