# Building and checking it again

Everything runs from a clone of this repository, on Linux. Used here: GCC 13.3.0, Python 3.13 (standard library
only), Lean 4.33.1, Zig 0.13.0.

## A program

    cd experiments/s1-aot
    ./aot.py build recipes/json.aot OUT          # translate, compile, run; fails unless "current"
    ./aot.py check recipes/json.aot OUT          # later: is OUT still what the sources give?

The first line of the output names the translation: a hash of the code images and of `translate.py`. With
this commit's sources, on 64-bit Linux:

| Recipe | Translation | Blocks |
|---|---|---|
| `fib.aot` | `22c800fa8f0066d2` | 930 |
| `traffic.aot` | `200ab3d12ac2ef95` | 968 |
| `glon.aot` | `abd467ca6b7e3987` | 1006 |
| `json.aot` | `94cf35ebdfb847ee` | 1091 |
| `patrol.aot` | `c69a6522e49d4bc4` | 979 |
| `kaka.aot` | `8cae9b7f75d97342` | 1017 |

`check-stale.py` builds in two directories and wants the same translation and the same program, byte for
byte. Another C compiler gives another program from the same `blocks.h`.

## The proof

Install Lean 4.33.1 (its `lean` and `lake` in the PATH) and get the branch with the model:

    git fetch origin research/glon-formal-verification
    ./lean-setup.sh WORK                         # refuses any model but the one in MODEL-PIN
    ./prove-blocks.sh WORK OUT/blocks.h          # checks the proof, then the file

Expected: `depends on axioms: [propext, Classical.choice, Quot.sound]` for `block_correct`, `s1_run_correct` and
`s1_run_complete`, and `all as proved` for
each file. `results/proof.txt` has the output for the evaluator in every profile and for every recipe.

## The tests

    ./random_diff.py 911 12000 16 -O0            # seed, programs, programs at a time, compiler flags
    CC="cc -m32" ./random_diff.py 914 6000 16    # 32-bit cells; needs gcc-multilib
    ./check-mistakes.py
    ./check-stale.py
    ./runtime_diff.py WORK 1000 700              # the proved rules against s1_aot.c; after prove-blocks.sh
    ./check-rules.py WORK                        # wrong rules must have no proof
    ./lean_diff.py WORK 48 600 32 -O1            # against the model; also 64, windows, or a profile's name

For `windows`, `WINCC` names a compiler for x86_64 Windows and `WINE` what runs its programs.

The regression suite with native code: `./evaluators.sh EV`, then with `S1_AOT_BLOCKS=EV` in the environment and `cc-aot`
standing in for `cc` in the PATH (`S1_AOT_CC` names the real one), `bash scripts/ci/native-suite.sh`.

## The timings

    ./build_apps.sh BIN && ./bench_apps.py BIN ../.. 3

Four programs of each: `frozen`, `fast`, `evaluator`, `package`. The output must be the same on all, or it says
NO. For Windows give `build_apps.sh` a cross compiler and `.exe`, and copy BIN and the repository there.
Results: `results/apps-cloud.txt`, `results/apps-windows.txt`.
