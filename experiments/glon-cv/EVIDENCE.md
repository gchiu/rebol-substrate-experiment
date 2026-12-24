# Should the algorithm notation be part of Intent?

The times and code cells below are those of the release
`glon-cv-experimental-1`, on which the decision was made. Both applications were
then made faster: `PERFORMANCE.md`.

**Decided on 24 December 2026: no. It stays a separate language that targets
Glon.** This is the evidence for that decision. The notation is defined in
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

The second application's routines were added to the same test: 594 more random
programs and 15 routines of both applications, 6,630 calls for each target, no
differences, and all 186 rule-breaking calls reported.

**Speed and code space**, on a 64 x 64 matrix, for both applications:

| Routine | masm | plain Glon | Glon, checked | plain / masm | masm code cells |
|---|---:|---:|---:|---:|---:|
| `threshold` | 0.29 ms | 164 ms | 391 ms | 566 | 158 |
| `border` | 0.35 ms | 275 ms | 383 ms | 775 | 309 |
| `find` | 0.23 ms | 146 ms | 234 ms | 649 | 119 |
| `pgm-row` | 0.35 ms | 152 ms | 234 ms | 432 | 243 |
| `mark` | 0.21 ms | 94 ms | 316 ms | 449 | 103 |
| `chain-code`, one pixel | 0.003 ms | 0.095 ms | 0.25 ms | 32 | 289 |
| `next`, one pixel | 0.003 ms | 0.057 ms | 0.053 ms | 19 | 237 |
| `convolve` | 7.13 ms | 4457 ms | 5598 ms | 625 | 366 |
| `largest` | 0.16 ms | 94 ms | 195 ms | 574 | 97 |
| `grey-votes` | 0.33 ms | 138 ms | 346 ms | 422 | 134 |
| `at-least` | 0.17 ms | 108 ms | 193 ms | 625 | 103 |
| `peak?`, one 9 x 9 window | 0.012 ms | 4.23 ms | 5.73 ms | 352 | 207 |
| `hough`, 32 pixels voting | 0.77 ms | 528 ms | 1035 ms | 683 | 307 |

A plain routine takes no code cells. The routines that need masm for speed fill
the Intent stack's 935 free cells: contour uses 875 and leaves 60, line
detection uses 920 and leaves 15. Routines that call others cannot be masm
words at all.

## The execution contracts

- **Memory.** Every masm routine was run beside a word with the same arguments
  that does nothing, from the same saved memory, and all 4,194,304 cells were
  compared afterwards. The only differences were the matrix it is meant to
  write, at most 13 scratch cells and at most 4 unused data-stack cells. Stack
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

## Windows

Native 64-bit programs. The documented build needs MSYS2, which is not on
that computer, so Zig 0.13 was used with the unchanged sources and Makefile of
`ci/gv-port-1-windows-demo`; that branch was not merged. The contour branch's
own runtime, a visible window and real mouse input are untested there.

- The application starts, loads the image and finds the same 662 border pixels.
- 176 of 176 comparisons with RedCV agree, on the four images in `images/`.
- Program 579 KB, with 32 DLLs of 18.1 MB. Peak memory 97 MB.
- On `leaf`: start 3.0 s, border 9.6 ms, trace 182 ms. Compiler and runtime
  differ from the Linux run, so the times are not a comparison.
- 111 code cells were free with the first version of the compiler, 12 on this
  branch.
- The test programs needed two changes to run on Windows, now made: calls that
  Windows lacks, and backslashes in paths, which the host refuses.

The contour application was retested with commit `5b637325`, whose test programs
run on Windows as committed: 176 of 176 comparisons agree, 127 code cells are
free, peak memory is 71 MB, border 9.1 ms and trace 167 ms.

Both applications were then run in visible windows with real mouse input
(Windows 10.0.22631, screen scale 125 %). Every control works. Contour finds the
same 662 border pixels. Line detection finds 499, 18 and 4 lines in `square` at
thresholds 32, 60 and 100 and 25 in `leaf` at 60, as RedCV does. It takes 30 s
to start and 55 s for the 499 lines, and does not answer Windows for up to 26 s
while it loads: the host runs all of an application's queued steps before it
handles window events again. Peak memory: contour 76 MB, line detection 130 MB.

## What the OpenViking records say

All 242 records under `glon/engineering-memory` were exported on 24 December
2026 and searched; the ones below bear on this. None mentions RedCV or an
algorithm notation.

| Record | What it says | Here |
|---|---|---|
| `masm-vocabulary-acceleration` | A masm worker needs an ordinary Glon reference, a shared differential test and a public wrapper that validates; scratch A, B, C, F only; no yielding | The two targets are the reference and the worker, and the test exists. The wrapper is missing, and more scratch cells are used |
| same, and `pending-decisions` | Mutable strings are deferred | The matrix is one |
| same | Each definition is a permanent root that every collection visits. 10 unused helpers cost 18% in one test. No automatic acceleration framework without evidence | Helpers are kept to one, `matrix/poke` |
| `architecture-and-invariants`, `gl-doc-iteration-01` | Glon has no loop syntax. Loops are optional library words, provisional | The notation has `while`; in Intent it would add a loop form to the GUI layer |
| `glon-architecture-1.0-aspirational` | "The small system must not pay for the large system." Intent is GUI structure and actions. New capabilities are composed, not accumulated | A separate compiler costs an application nothing it does not use |
| `game-dialect-objective`, `sql-dialect-01`, `glon-binary-dialect-01` | Each domain has its own dialect beside Intent | A precedent for a separate one |
| `sql-dialect-01` | Glon code cannot read how a word is spelled | The notation could not be compiled inside Glon as it stands: `m/:i` has to be taken apart |
| `task-iter-1-report` | A known collector fault can stop a program when a task collects after a yield; not fixed on every branch | Not met in the task test here |

## The second application

RedCV's `hough1.red` finds straight lines: it detects edges, lets every edge
pixel vote for each of the 180 lines through it, shows the votes as an image
and picks the peaks. It was chosen because it needs what the contour sample did
not: floating point, a matrix that is not an image, and routines near the
13-variable limit.

**It agrees with RedCV.** RedCV's own routines were run on the same nine images.
In 90 comparisons (edges, binary image, accumulator, its size and maximum, the
grey picture of the votes at three contrasts, and the lines at three
thresholds) nothing differs beyond RedCV's rounding, described next.

- RedCV's floating point can lose 1 grey level when it draws the votes: 581
  cells on two of the images. The tests count those cells and compare Glon with
  the exact answer.
- RedCV means to skip an angle after a vote that is not a peak, but writes
  `t: t +1`, which Red reads as `t: t` and a separate `+1`. Nothing is skipped.
  The port does what RedCV does.

**What it shows about the notation**

| Question | Answer |
|---|---|
| Did the grammar have to change? | No. All of RedCV's routines are written in it as it was |
| Floating point | Not needed for the same answers. cos, sin and sqrt 2 are whole numbers in units of 1/2^40, from a table made beforehand. That needs 59-bit integers, so it would not work in the browser build, which has 27 |
| 13 variables a masm routine | Just enough: the convolution and the voting loop use all 13 |
| Missing | A remainder operator, written out as `a - (a / b * b)`; a clear or fill; routines calling routines in masm |
| Shared with the first application | `cv/threshold`, `cv/find` and the image reader |

**Code space is the real limit.** All ten routines that can be masm words need
1,785 cells and the Intent stack leaves 935. The reader, the convolution and the
votes take 920 with their helper, and 15 are left. The rest run as plain Glon,
which is why it is slow:

| 256 x 256, `square` | Glon | RedCV |
|---|---:|---:|
| edges (convolution), masm | 110 ms | 9.0 ms |
| votes, masm, with clearing and the maximum | 1,539 ms | 54.9 ms |
| binary image, plain | 1,723 ms | 0.5 ms |
| maximum, plain | 1,340 ms | not timed alone |
| grey picture of the votes, plain | 2,161 ms | 0.4 ms |
| lines at threshold 60, plain | 1,784 ms | 1.5 ms |

The window takes 16 to 18 s to start or load an image and 1.8 s for Get Lines
at threshold 100. At 32, with 499 lines to find and draw, it takes 34 s. Peak
memory is 51 to 64 MB. RedCV is 32-bit and was timed without a window.

**What Intent lacked.** A slider (there are - and + buttons), drawing a line
(rows of rectangles), anything drawn over an image, and a public way to reach a
face's node. None of these concerns the notation. Heap space also ran out when
a large matrix was made anew for each run, so matrices are kept and cleared.

**What this says about the question.** In both applications Intent and the
notation meet in one place only: Glon code calls a routine by name with numbers
and matrices. The second application needed more of Intent and more of the
notation, and no need of one was met by the other.

## Decision

It stays a separate language that targets Glon, and Intent applications call
its routines by name, as both do. The reasons:

- Intent describes what is on the screen and what a button does. This describes
  integer loops over matrices. They share no grammar, and Intent is read as
  data inside Glon while this is compiled beforehand by Python.
- In Intent, its loops and unchecked matrices would become part of the GUI
  layer's contract, for every application, before the departures in
  `NOTATION.md` are settled.
- The second application did not strengthen the case for joining them. It would
  not have been shorter, faster or smaller inside Intent.
- The decision can be changed later. The generated file is ordinary Glon, and a later
  decision to join them changes where a routine is written, not what it means.

Either way, code space matters more than where the notation lives. Two hot
loops and a file reader fill what the Intent stack leaves.
