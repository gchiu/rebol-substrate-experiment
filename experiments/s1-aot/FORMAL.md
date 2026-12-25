# Proofs about the AOT backend

**Result.** Two things are proved in Lean 4, against the pinned model of frozen S1, for any cell width and any
size of memory:

1. **A block**: what `translate.py` writes for a block of S1 code does what S1 does, and touches nothing outside M.
2. **A run**: `s1_run`'s rules for choosing blocks, dropping them when code changes, and interpreting the rest do
   what S1 does, whatever a program does to its own code and whatever C does to memory between runs.

The translator need not be trusted for a file that `prove-blocks.sh` has passed: Lean makes the whole file again from its
cells, with the proved translation, and wants the same text. That the C text of `s1_aot.c` follows the rules of the
second proof is **tested, not proved**. `TRUST.md` lists everything that is still trusted.

    ./lean-setup.sh WORK                      the pinned model (MODEL-PIN), a few seconds
    ./prove-blocks.sh WORK OUT/blocks.h ...   checks both proofs (15 s), then the files
    ./runtime_diff.py WORK 1000 700           compares the rules with s1_aot.c, turn by turn (1 to 2 min)
    ./runtime_apps.py WORK OUT 16 10000       the same inside real programs
    ./check-rules.py WORK                     12 wrong rules, none of which may have a proof (1 min)
    ./check-header.py WORK OUT/default.h      18 changed files, all of which must be refused
    ./aot.py build RECIPE OUT --lean WORK     the second as part of a build

# 1. A block

## How

| Step | File | |
|---|---|---|
| 1. The translation, written again in Lean, and what each C statement it writes means | `lean/Blocks.lean` | 11 kinds of statement, 6 ways out |
| 2. The proof that the two agree | `lean/BlocksProof.lean` | `block_correct` |
| 3. The comparison: takes the table and the cells from a generated file, makes the whole file again with step 1, and wants the same text, character by character, tables and all | `lean/Header.lean`, `lean/CheckBlocks.lean` | about 1 s for a file |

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
outside M, a computed address that is cell 0 or 1, a store into code, or an unknown opcode or HOST id, the frozen text is given
**exactly** the model's state, and does the rest itself. (Where the address is a known 0 or 1, IP or SP, the block does it.)

`block_inside` (`lean/Inside.lean`): once `BEGIN` has let the block in, every cell of M that it reads or writes exists.
`Header.lean` asks for the condition, `inside`, of every block of a file.

A file with a number that needs 64 bits says so in an assertion, so that it cannot be compiled for smaller cells.

Results of + - *, NEG and DROP's SP + 1 that do not fit a cell wrap round, as `-fwrapv` makes C do. The pinned model stops
there; `lean/Wrap.lean` adds that one rule to it, unchanged otherwise (`wexec_eq`), and
`block_correct_exec` states the result against the model's own `exec`.

A block that is left without `HAND_OVER` has done at least one instruction.

# 2. A run

| Step | File | |
|---|---|---|
| 1. The rules of `s1_aot.c`, under its names: `look_again`, `wrote`, `careful`, the comparison at the start, the interpreter, and the jumps between them | `lean/Runtime.lean` | `turn`: one block, one interpreted instruction or one frozen turn |
| 2. The proof | `lean/RuntimeProof.lean` | `s1_run_correct`, `s1_run_complete` |
| 3. The comparison with the C: a copy of `s1_aot.c` says at every turn where it is, IP and SP; after every frozen turn a hash of `native[]` and `covered[]`; at the end a hash of M and what was printed. The Lean rules say the same | `runtime_diff.py`, `runtime_apps.py`, `said.py`, `lean/TraceRuntime.lean` | `results/runtime.txt`, `results/apps-runtime.txt` |

## What is proved

Take any blocks that lie in the code region, tables as any earlier run left them, and **any** memory.

- `s1_run_correct`: if `s1_run` is still running after k turns, S1 comes to the same machine, all of M included, with the
  same output (PUTCHAR, PRINT and DUMP), after k or more instructions. If it has stopped, S1 stops in the same way, with the same machine and output.
- `s1_run_complete`: where S1 stops, `s1_run` stops too. So neither runs for ever while the other does not.
- The tables it leaves are fit for the next run (`Table`), and `fresh_table` says the same of the first
  `look_again`. So the two hold for every call of `s1_run`, one after another, with anything written to M in between.

S1 here is the model with `Wrap.lean`'s rule and one more that `s1.c` defines and the model leaves out: after an unknown
HOST id it goes on (`fstep`). "Stops" is HALT, an unknown opcode, or one of the model's faults: an access outside M, a division by 0 and the like, to which
C gives no meaning. The proof says that both get there from the same machine, and nothing about what follows.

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

No mistake in `s1_aot.c`. Its only change is an assertion that the tables' 16 bits are enough and that code starts at 256.

`check-rules.py` puts 12 wrong rules into the Lean text, such as `SP < CODE_END` for `SP <= CODE_END` or
a store's target not looked at. None has a proof. Put into the C, forgetting any one of the three cells around SP, or writing
`<` there, is noticed by `runtime_diff.py`, but takes a few hundred programs: the stack must end exactly where the code does.

## Inside real programs

A program's run has up to a billion turns, too many to follow in Lean. `runtime_apps.py` draws places at random: any turn,
turns at `enter`, turns in the interpreter, and calls of `s1_run`. There the C writes down all of M and
the tables, and `turn` goes on from that. Each program runs with all its blocks, and with Glon's evaluator's only, so
that native code and the interpreter alternate. This is a sample, not the whole run.

# What both rest on

Lean reports the axioms: `propext`, `Classical.choice`, `Quot.sound`, the usual three. There is no `sorry`.
`prove-blocks.sh` fails if that changes, if the model is not the pinned one, or if a file is not what Lean makes of it.
Everything else that is trusted: `TRUST.md`.

# What next would cost

What is left is C itself: proving that `s1.c` is the model, or that `s1_aot.c` follows `Runtime.lean`, needs a semantics of
C, such as CompCert's, CN's or VST's. The rules are now written down one by one, about 200 lines, so `s1_aot.c`'s
side is small: the functions `look_again`, `wrote` and `careful` would be the place to start.
