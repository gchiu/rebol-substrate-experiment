# Should the algorithm notation be part of Intent?

Evidence for that decision, 24 December 2026. The notation is defined in
`NOTATION.md`. Nothing here is merged. S1, the runtime and the host are
unchanged.

Everything was run on Linux x86-64 with the desktop-4m profile, unless a line
says Windows. `./check.sh`, `tests/check-notation.sh` and `tests/excluded.py`
repeat it; `results/` has what they printed.

## Interpreted and compiled execution

Each routine can become a masm word (compiled) or a Glon function (interpreted
by Glon's evaluator). `tests/interp.py` executes the notation's rules directly
and is the reference for both.

**Correctness.** 3,000 random programs and seven of the port's routines on
random matrices: 12,018 calls for each target, comparing the answer and every
element of every matrix. No differences. In another 822 calls the program broke
a rule (index, overflow, division by 0); checked Glon reported every one.

**Speed and code space**, on a 64 x 64 matrix:

| Routine | masm | plain Glon | Glon, checked | plain / masm | masm code cells |
|---|---:|---:|---:|---:|---:|
| `threshold` | 0.27 ms | 124 ms | 278 ms | 463 | 166 |
| `border` | 0.28 ms | 170 ms | 293 ms | 608 | 317 |
| `find` | 0.21 ms | 117 ms | 205 ms | 551 | 123 |
| `pgm-row` | 0.35 ms | 130 ms | 228 ms | 373 | 251 |
| `mark` | 0.21 ms | 90 ms | 256 ms | 433 | 115 |
| `chain-code`, one pixel | 0.004 ms | 0.09 ms | 0.25 ms | 23 | 293 |
| `next`, one pixel | 0.002 ms | 0.06 ms | 0.05 ms | 28 | 237 |

A plain routine takes no code cells. The routines that need masm for speed fill
the Intent stack: 907 of its 935 free cells, 28 left. All seven as masm would
need 1,502 with no helper, and the five routines that call others cannot be
masm words at all. One more matrix routine does not fit.

## The execution contracts

- **Memory.** Every masm routine was run beside a word with the same arguments
  that does nothing, from the same saved memory, and all 4,194,304 cells were
  compared afterwards. The only differences were the matrix it is meant to
  write, at most 9 scratch cells and at most 3 unused data-stack cells. Stack
  pointers and emitted code were unchanged, and nothing was allocated or
  collected (`tests/contract_test.c`).
- **Names, collections, tasks.** Globals named like a routine's variables keep
  their values. Matrices survive collections between calls. Three tasks
  interleave compiled routines with yields and allocation, correctly
  (`tests/contracts.py`).
- **Bounds.** With every index checked, the whole application still agrees with
  RedCV on the 64 x 64 image, and executing the notation directly on all nine
  images finds no index outside the guarded matrix.
- **Not respected.** A matrix is a STRING! written in place with values above
  255; masm routines trust their arguments; division by zero in one stops the
  process. `NOTATION.md` section 7 has the details.
- `modules/task.glon` takes 2,276 code cells, so an application with the Intent
  stack, tasks and masm routines does not fit today.

## The 66 comparisons left out against RedCV

Confirmed. They are the border count, chain code and perimeter where the shape
touches the last line; RedCV then reads past the end of its matrix. RedCV's own
unmodified functions were run on matrices with zeros placed after the end
(`reference/edges.red`), and an independent Python version of the border and
chain code was run on whatever memory RedCV had read.

- With zeros after the matrix, RedCV, Glon and the Python version give the same
  answers in all 66.
- RedCV's own varying answers equal the Python version given the same stray
  memory, and every border difference is on the last line. So the stray memory
  is the whole cause.
- On the baboon image that memory changed during RedCV's call. The answers
  still agreed.

The other 384 comparisons were repeated with the new compiler: all agree.
