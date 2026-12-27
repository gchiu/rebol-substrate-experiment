# Milestone: the Glon compiler compiles itself

December 2026, branch `experiment/glon-self-compile`. An experiment; not part of `main`.

The core of the compiler from Glon to masm, 298 functions, is compiled by the compiler, and what comes out compiles it again. Three generations are the
same file, byte for byte, and the same as what the independent Python version, `reference.py`, writes. No Python takes part. S1 is the frozen one, unchanged.

| | |
|---|---|
| functions of the core compiled | 298 of 298, 60,345 cells of code |
| `core.glon`, the source | `8a0a50c7682c6edd91e6f6241923c8df99712d8b15f761c816a25e56b9674182` |
| stage 1, by the evaluated compiler | `6762bf61eece230c3178c64f22d9b5e5d3965c2773996e5ad00b0b2e62e78cbb` |
| stage 2, by stage 1 | `6762bf61eece230c3178c64f22d9b5e5d3965c2773996e5ad00b0b2e62e78cbb` |
| stage 3, by stage 2 | `6762bf61eece230c3178c64f22d9b5e5d3965c2773996e5ad00b0b2e62e78cbb` |

(SHA-256.) What was tested, on which interpreter, and which runs first came to a time limit: [WSL-RESULT.md](WSL-RESULT.md). How it works: "The compiler compiles itself" in [../README.md](../README.md).

## Do it again

Needed: 64-bit Linux or WSL2, `git`, `sh`, `make`, a C compiler, about 2 GB of free memory. Not Python. The tags are needed: the build checks S1 against `s1-frozen-v1`.

```sh
git clone --branch experiment/glon-self-compile https://github.com/gchiu/rebol-substrate-experiment.git
cd rebol-substrate-experiment
./check-frozen-s1.sh                                  # "OK: S1 substrate frozen ..."
cd experiments/glon-to-masm
./build.sh /tmp/g2m                                   # some seconds
GLON=/tmp/g2m/glon self/bootstrap.sh /tmp/g2m-boot    # 3 to 7 minutes on frozen S1
```

It ends with `all right` and exit 0, and `/tmp/g2m-boot/result` has the four hashes above. For a quick look, `FAST=1 ./build.sh OUT` uses `../s1-fast`, another
interpreter of the same machine; the hashes are the same, but only a run on frozen S1 counts as a reproduction.

With Python 3 also:

```sh
GLON=/tmp/g2m/glon python3 self/check-core.py /tmp/g2m-boot     # is really every function compiled?
GLON=/tmp/g2m/glon python3 full.py /tmp/g2m-full                                        # every table of the compiler, filled
```

## Time

On a laptop (Ryzen 5 7535U, WSL2, shared with other work), frozen S1: the build 7 s, the whole bootstrap with its comparisons 409 s. Time of what is compiled, against the
evaluator, is in ../README.md, "What the new parts gain": a call with a string 1.595 s and 0.026 s for 100,000 times; `raise` gains nothing.

## Limits

**How deep a source may be nested.** The compiler goes into blocks and expressions by calling itself, and the return stack of the machine is short. Measured on 28 December 2026,
the deepest that was compiled:

| nested in one another | this branch, evaluated compiler | this branch, compiled compiler | the six older branches |
|---|---|---|---|
| `either` | 5 | 115 | 6 |
| `loop/repeat` | 4 | 56 | 4 |
| `+ 1 + 1 ...` | 24 | 189 | 26 |
| one more | the error `source-too-deep` | that error, or the function is refused | **the machine stops** |

So here nothing is written and the reason is said. On `experiment/glon-to-masm`, `-density`, `-blocks`, `-integration`, `-reliability` and `-replacement` this is **not repaired**: the
seventh `either` inside another stops the machine that runs the compiler, without a message about the source. No wrong output was seen. Mixed nesting comes to its limit at other
depths; `deep.py` tries that. Three sources of this repository compile only with the compiled compiler: `demos/kaka/kaka-draw.glon`, `view/glon/vid_look.glon`, `demo/shop/demos/linda.glon`.

**Tables.** The compiler nearly fills its own: 46,260 of 48,000 instructions, 298 of 320 functions. A core that grows needs larger ones first.

**What is not compiled.** `driver.glon`, 27 functions: files, the order of the steps, errors, SHA-256. They are in `interpreted`, and `check-core.py` fails if there is one more.

## Still to be verified

- **Nobody else has done it.** One builder wrote the compiler, its Python counterpart and the tests, and ran them. An independent person, on another machine, should follow "Do it
  again" from a fresh clone and compare the hashes. Until then this is a claim with evidence, not a confirmed result.
- That the three stages are the same shows that the compiler repeats itself, not that it is right. That it is right rests on the comparisons with `reference.py` and the evaluator, and on
  the Lean proofs, which cover pieces of code and small programs, not the whole compiler.
- Native Windows and other processors than x86-64 have not been tried with this commit, and no large application has been compiled with it.
