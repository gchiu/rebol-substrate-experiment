# Building Glon without Python

Everything that belongs to building Glon can be made with a C compiler, `sh`, `make` and Glon itself, also from a source archive without Git history:

    sh build-all.sh SOURCE OUT              # all of it, and a run of what was made; about 2.5 minutes on 4 cores
    sh without-python.sh SOURCE WORK        # the same where no Python can run, with every started program written down
    sh without-python.sh SOURCE WORK all-faults     # ten planted faults, each of which must be noticed; about 8 minutes

    PYTHON=python3 sh check-id.sh OUT WORK2 # the rule for a translation's name, and that a changed source is reported
    python3 check-tools.py GLON RUN TRANSLATOR WORK3 LEAN      # do the comparison tools notice a fault? 23 planted ones; about 10 minutes

What was Python in the build and what does it now:

| Made | Before | Now |
|---|---|---|
| S1 code as C, for native programs | `translate.py`, `aot.py` | `../s1-aot-glon/translate-glon`, `../s1-aot/aot.sh` |
| Glon's evaluator as C, for each profile | `translate.py` | `../s1-aot/evaluators.sh` |
| Glon functions as masm | (`reference.py`) | `../glon-to-masm/glon-to-masm` |
| Compiled code as a module | `image.py`, which read a table in `reference.py` | `../glon-to-masm/modules/image` |
| Modules as numbers | `pack.py` | `../glon-to-masm/modules/pack` |
| The frozen S1 is the frozen one | a Git tag | SHA-256 values in `check-frozen-s1.sh`; in a clone the tag too |

The Python versions are kept as references. Tests, timings, studies, documentation pages and release packages still use Python; none of these is needed to build.
Lean is needed only for the proofs.

`expected` lists what must be there, with the SHA-256 of each generated file: these are the same on every 64-bit Linux, whatever the C compiler. After a change to
the sources they differ; then compare with the Python versions first (`compare.py`, `compare-aot.py`), and take OUT/made as the new `expected`.

`calls` has a call for each program in `../glon-to-masm/programs`, and its answer. Each is run four ways: evaluated, compiled, as a module, and packed. In the last three it must
be seen that compiled code was entered, since the evaluator would give the same answer.

## The checks of the checks

Two programs that both do nothing say the same. So each tool that compares is itself tried with programs that say nothing, stop, or change one answer:
`../s1-aot/compare-aot.py`, `../s1-aot-glon/compare.py`, `../glon-to-masm/compare.py` and `../glon-to-masm/modules/compare.py` have a `check-…` of their own or do it by themselves;
`check-tools.py` does it for `fuzz.py`, `tasks.py`, `modules/test.py`, `modules/packed.py`, `random_diff.py`, `replay.py`, `runtime_diff.py` and `lean_diff.py`.

Lean (`../s1-aot/prove-blocks.sh`) makes each file of generated C again from its cells and finds the same text: so it was for the seven native programs of `build-all.sh` and for the nine
evaluators, all 64-bit. That is about the C text; what the C compiler makes of it is tested, not proved.

`results/python-by-hand.txt` has the 47 Python files that nothing starts, and why each stays.

## What this does not show

- Native Windows is not covered: `aot.sh` and `translate-glon` are written to work in Git Bash, but that is to be tested by itself.
- The C compiler, the shell and `make` are taken as they are, and so is what was used to build those.
- A committed file could itself have been made by Python. `results/sources-used.txt` lists the 181 committed files that `build-all.sh` read, from a trace of the files it opened, with
  copying left out; none of them is made by a program. `expected` is compared with files made now, and none is made from it.
