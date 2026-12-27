# Building and checking it again

Everything runs from a clone of this repository, on Linux. Used here: GCC 13.3.0, Lean 4.33.1, Zig 0.13.0.
Building needs a C compiler, `sh` and `make`; the tests and the timings also Python 3.13 (standard library only).

## A program

    cd experiments/s1-aot
    ./aot.sh build recipes/json.aot OUT          # translate, compile, run; fails unless "current"
    ./aot.sh check recipes/json.aot OUT          # later: is OUT still what the sources give?

The first line of the output names the translation: the first 16 digits of the SHA-256 of `blocks.h` without its name. With
this commit's sources, on 64-bit Linux:

| Recipe | Translation | Blocks |
|---|---|---|
| `fib.aot` | `51b36ad8c3173231` | 932 |
| `traffic.aot` | `52ca7482f83a865d` | 970 |
| `glon.aot` | `dbcc18fdf93c7b09` | 1008 |
| `json.aot` | `efb501d2be0ffcc4` | 1093 |
| `patrol.aot` | `c8eabf9877b8f764` | 981 |
| `kaka.aot` | `845cfc57eff4cc0d` | 1019 |

`check-stale.py` builds in two directories and wants the same translation and the same program, byte for
byte. `compare-aot.py WORK` wants the same from `aot.py`, and `compare-aot.py WORK faults` plants mistakes. Another C compiler gives another program from the same `blocks.h`.

## The proof

`./lean-install.sh DIR` gets the pinned Lean 4.33.1 and says what to put in the PATH. Then get the branch with the model:

    git fetch origin research/glon-formal-verification
    ./lean-setup.sh WORK                         # refuses any model but the one in MODEL-PIN
    ./prove-blocks.sh WORK OUT/blocks.h          # checks the proof, then the file

Expected: `depends on axioms: [propext, Classical.choice, Quot.sound]` for `block_correct`, `block_inside`,
`s1_run_correct` and `s1_run_complete`, and `all as proved` for
each file. `results/proof.txt` has the output for the evaluator in every profile and for every recipe.

## The tests

    ./random_diff.py 911 12000 16 -O0            # seed, programs, programs at a time, compiler flags
    CC="cc -m32" ./random_diff.py 914 6000 16    # 32-bit cells; needs gcc-multilib
    ./check-mistakes.py
    ./check-stale.py                             # aot.sh; also check-stale.py aot.py
    ./compare-aot.py WORK
    ./runtime_diff.py WORK 1000 700              # the proved rules against s1_aot.c; after prove-blocks.sh
    ./runtime_apps.py WORK OUT 16 10000          # the same inside real programs
    ./check-rules.py WORK                        # wrong rules must have no proof
    ./check-header.py WORK EV/default.h          # changed files must be refused; EV as below
    ./lean_diff.py WORK 48 600 32 -O1            # against the model; also 64, windows, or a profile's name

For `windows`, `WINCC` names a compiler for x86_64 Windows and `WINE` what runs its programs.

The regression suite with native code: `./evaluators.sh EV`, then with `S1_AOT_BLOCKS=EV` in the environment and `cc-aot`
standing in for `cc` in the PATH (`S1_AOT_CC` names the real one), `bash scripts/ci/native-suite.sh`.

`./ci.sh proof|tests|changes|apps WORK` runs all of this as the workflow `glon-aot-verify.yml` does.

## The timings

    ./build_apps.sh BIN && ./bench_apps.py BIN ../.. 3

Four programs of each: `frozen`, `fast`, `evaluator`, `package`. The output must be the same on all, or it says
NO. For Windows give `build_apps.sh` a cross compiler and `.exe`, and copy BIN and the repository there.
Results: `results/apps-cloud.txt`, `results/apps-windows.txt`.
