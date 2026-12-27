# Native code for S1, made ahead of time (experimental)

S1 code that is known when a program is built becomes C, and is compiled in with the rest. No opcode is
added, nothing is made executable at run time, and equivalence is **strict**: every cell of M that S1
writes is written.

Three backends, side by side. A program is linked with one of them:

| Backend | File | |
|---|---|---|
| Frozen S1 | `s1.c` | the authority; unchanged |
| Fast interpreter | `../s1-fast/s1_fast.c` | `s1_run_fast` inside this one |
| Ahead of time | `s1_aot.c` with a file made by the translator | contains the other two |

Nothing uses it by default. How to build and check everything again: `BUILD.md`.

## Building a program

    ./aot.sh build recipes/json.aot OUT     translate, compile, run, and require "current"
    ./aot.sh check recipes/json.aot OUT     is OUT still what the sources give?  exits 1 if not

A recipe names the C sources, the memory profile, and how the program loads each of its
applications. `aot.sh` never keeps a translation: each build makes it again from the sources. It needs a C compiler, `sh` and `make`, and no
Python: the translator is the one in Glon (`../s1-aot-glon`), run by `$GLON`, or on frozen S1 if there is none yet (`translator.sh`).
`aot.py` with `translate.py` is the reference: `compare-aot.py` wants the same translation and the same program from both.

Other ways: `./evaluators.sh OUT` translates Glon's evaluator alone, for each profile, and
`S1_AOT_BLOCKS=OUT CC=$PWD/cc-aot make ...` puts it into any makefile.

## How it works

1. `code_dump.c`, a build with the fast interpreter, writes down the code region when a program ends:
   Glon's evaluator, and behind it the masm of whatever was loaded.
2. The translator, `translate-glon` or `translate.py`, cuts that into blocks and writes C. Within a block IP is a constant, SP moves
   once, and a value just pushed is not read back.
3. `s1_aot.c` runs a block **only while the cells it was made from still hold the same**. Everything else
   runs in an interpreter in the same file: the fast one's text with more checks.

| What changes code | What happens |
|---|---|
| C between runs: the assembler, masm, a loader | `s1_run` starts by comparing the code region with what it last saw, and looks at every block again if it differs |
| A store by the program | It is carried out one instruction at a time by the frozen text; the blocks that no longer match are dropped at once, also the one that did it |
| A stack that reaches into the code | The same, for every push |

Division by 0 or -1, addresses outside M, the registers' own cells, unknown opcodes and HOST ids, and HOST
12 to 15 go to the frozen text with M[0] and M[1] right, as in the fast interpreter.

## Stale translations

A translation that no longer fits is never wrong, only slow. It is noticed in two places.

**When building.** The translator puts the hash of the translation's own text into the file and the program. It says that the file is whole,
not that it is current. The same sources give the same file and
the same program, byte for byte, in any directory. `aot.sh check` makes the translation again and compares.

**When running.** At its end the program compares M with its translation, and writes to standard error
if they do not fit:

    s1-aot: STALE: the application's masm is not what was translated (translation ae32142983c0279e)
    s1-aot:   evaluator: 930 of 930 blocks in use
    s1-aot:   masm: 1238 cells; nearest to one: 63 of its 64 blocks in use, 1 differ, 0 cells behind it

| Verdict | |
|---|---|
| `current` | nothing is written unless asked |
| `STALE: Glon's evaluator ...` | the evaluator changed, or another profile |
| `STALE: the application's masm ...` | other masm, or loaded in another order |
| `INCOMPLETE` | all fits, and there is masm behind it that was not translated |

`S1_AOT_REPORT=1` always reports, `0` never; `S1_AOT_LOG=FILE` writes to a file, for windowed programs.
C can ask with `s1_aot_status()` (`s1_aot.h`). A program that changes its own code is not called
stale for it. A program built with the evaluator alone does not report its masm. A program that dies of a signal
reports nothing.

## Checked

| Test | Result |
|---|---|
| `prove-blocks.sh`: Lean 4 proves what a block does and that the rules for choosing, dropping and interpreting give whole runs like S1's, and finds every block of a generated file to be the proved translation (`FORMAL.md`) | the evaluator for each profile and every recipe, 930 to 1,091 blocks each: all (`results/proof.txt`) |
| `random_diff.py`: random programs, half of them changing their own code. Each runs as it is, after C has replaced its code, and with one cell changed. All of M, output, signal | 79,554 runs, 0 differ. GCC -O0 and -O1, Clang -O2 (Zig), the form without computed jumps, and 32-bit cells |
| `runtime_diff.py`: the rules proved in Lean against `s1_aot.c`, at every turn: position, IP, SP, live blocks, and M at the end | 4,652 runs, 115,724 turns, 0 differ (`results/runtime.txt`) |
| `runtime_apps.py`: the same inside real programs, with the full evaluator, from places drawn at random | 5,373,741 turns from 305 places in seven applications, 0 differ (`results/apps-runtime.txt`) |
| `check-rules.py`: 12 wrong rules in the Lean text; `check-header.py`: 18 generated files changed in one place | none can be proved; all refused |
| `check-mistakes.py`: 14 mistakes put in on purpose | all noticed |
| `lean_diff.py`: the pinned Lean model, with cells of 64 and 32 bits, Windows' `long`, and three sizes of memory (`MODEL-COVERAGE.md`) | 0 differ |
| `check-stale.py`: reproducible, and every way to be stale is noticed | 19 of 19 |
| `scripts/ci/native-suite.sh` | 33 of 35 pass; `conformance` and `file-inplace` fail, as on frozen S1. The 18 View test targets give the same results as on frozen S1 |

A random run that dies outside M must leave the same M: there is nothing mapped around M in these tests.
In a normal build such an access hits whatever lies there, which C leaves undefined and
which differs between any two builds.

## Speed

Milliseconds, GCC -O2, cloud machine, best of 3 (`results/apps-cloud.txt`). "Evaluator" has native code for Glon's
evaluator only, "package" also for the program's own masm.

| Program | Frozen | Fast | Evaluator | Package | Frozen / package |
|---|---|---|---|---|---|
| fib 25 | 1,757 | 1,132 | 109 | 109 | 16.1 |
| Traffic, 25 cars, 300 steps | 2,923 | 1,840 | 207 | 220 | 13.3 |
| LaTeX to MathML, its tests | 48 | 31 | 6.3 | 7.0 | 6.8 |
| JSON, its J2 tests | 2,710 | 1,854 | 272 | 185 | 14.6 |
| DEFLATE, its unit tests | 122 | 76 | 12.0 | 11.6 | 10.6 |
| Patrol, the game's rules | 7,278 | 4,518 | 664 | 511 | 14.2 |
| Kaka, the game's rules | 2,246 | 1,400 | 172 | 151 | 14.9 |

A Windows laptop, built with Zig, on mains, best of 2 (`results/apps-windows.txt`). Measured
before the stale check was added:

| Program | Frozen | Fast | Evaluator | Package | Frozen / package |
|---|---|---|---|---|---|
| fib 25 | 3,250 | 1,866 | 145 | 145 | 22.4 |
| Traffic, 25 cars, 300 steps | 4,513 | 2,695 | 207 | 215 | 21.0 |
| LaTeX to MathML, its tests | 94 | 67 | 28 | 30 | 3.1 |
| JSON, its J2 tests | 4,194 | 2,395 | 343 | 226 | 18.6 |
| DEFLATE, its unit tests | 221 | 144 | 36 | 38 | 5.8 |
| Patrol, the game's rules | 13,080 | 6,771 | 909 | 750 | 17.4 |
| Kaka, the game's rules | 3,699 | 2,041 | 253 | 227 | 16.3 |

LaTeX and DEFLATE are short, and their times include starting the program.

## What it costs

- **Size.** About 0.3 MB for each program, of which the cells kept for comparison are 0.14 MB.
- **Building.** About 10 s more for each program with GCC.
- **The code region is compared at every `s1_run`**, about 2.5 microseconds.

## Continuous checks

`.github/workflows/glon-aot-verify.yml` runs `ci.sh` on every push to `experiment/s1-aot` and on pull requests that touch
the backend: the proofs from their sources, every generated file, the random and the real programs, and the
checks that mistakes are noticed.

## Files

The backend: `s1_aot.c`, `s1_aot.h`. Making blocks: `aot.sh`, `translator.sh`, `recipes/`, `code_dump.c`,
`evaluator.c`, `evaluators.sh`, `cc-aot`. The reference in Python: `aot.py`, `translate.py`, `compare-aot.py`. The proofs: `lean/`, `prove-blocks.sh`, `FORMAL.md`; what is still trusted: `TRUST.md`. Tests:
`random_diff.py` and `diff_driver.c`, `check-mistakes.py`, `check-stale.py`; against the model `lean_diff.py`,
`lean-setup.sh`, `runtime_diff.py`, `runtime_apps.py`, `said.py`, `check-rules.py`, `check-header.py`, `run_images.c`, `ExtRunner.lean`, `MODEL-PIN`, `MODEL-COVERAGE.md`. Timings: `build_apps.sh`, `bench_apps.py`, `results/`. Continuous checks: `ci.sh`, `lean-install.sh`.
