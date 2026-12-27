# Can the Glon-to-masm compiler compile itself?

> Since then it does: [the milestone](../../experiments/glon-to-masm/self/MILESTONE.md). What follows is the study from before.

Not yet. Of the 242 functions in its nine source files it compiles 16 today. Nothing that is missing needs a change to S1, the runtime or a memory profile.
This is a study: no file of the compiler is changed here.

    python3 survey.py WORK        # the counts below (results.txt)

## What stops it

| With this added, each on top of the one before | Functions | Cells of code |
|---|---|---|
| today | 16 of 242 | 1,286 |
| the words `s/raw-at` and `s/raw-length` of the string libraries are known | 65 | 7,989 |
| masm words may use the memory cells that `cells.glon` sets aside | 80 | 8,893 |
| constants inside functions: strings, and blocks given to `say` (302 of them) | 99 | 11,853 |
| `raise`; a few names and one masm word written otherwise | 198 | 34,628 |

The other 44: functions passed to functions, and those that call these; `judge` and `sin?`; reading and writing files; SHA-256's inner part, which allocates; `s/length`.
The counts come from the Python reference with the extensions only imitated. They say how much there is, not that it runs.

## Two limits of the machine

1. **Room for code.** All of it would be about 42,000 cells (34,628 for 198 functions, extrapolated). Beside the running compiler 314 cells are free of 20,224.
2. **Room for returning.** The compiler in Glon stops the machine at the seventh `either` inside another. Its own source goes to twelve. The Python reference has no
   such limit, and the earlier comparisons had no source as deep. It should say so instead of stopping; that is a fault to repair in any case.

The compiler's tables are also too small for its own source (83,000 bytes without comments; 40,000 are allowed). Larger ones fit the profile that it has.

## The way out for code

S1 runs a cell wherever it is, and the collector never moves data. The replaceable modules already put code at an address found while running. `arena-in-heap.patch`
takes that room from the ordinary heap instead of the code area: 16 lines of Glon and masm, one of them a word that `cells.glon` has already.

| Tried with the patch | Result |
|---|---|
| `modules/test.py`, 10 situations, tasks, and ten random programs in one Glon | the same as the evaluator, 892 values |
| `modules/packed.py`, 8 versions loaded in turn | the same, 819 values |
| 60,000 cells of room; `primes` loaded there and run, also on frozen S1 | right, and the room is outside the code area |

Not tried: large modules, and the native back end, which would run such code at the interpreter's speed until it is extended.
