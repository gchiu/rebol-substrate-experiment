# The self-compiling Glon compiler: reproduction on WSL

**Result: reproduced.** The compiler core compiles all 298 of its own functions, and stages 1, 2 and 3 are the same file, byte for byte.
Every test below has now ended without a difference, on frozen S1 as well as on fast S1. Three parts first ran out of time on frozen S1.
They are listed as timeouts, not as passes, and their later complete runs are listed separately.

| | |
|---|---|
| Commit | `77c4324affeffba6493f3ed154db0411c73bf803`, branch `experiment/glon-self-compile`; the commits after it only add documents |
| Machine | a laptop: AMD Ryzen 5 7535U, WSL2 kernel 6.18.58.1, Ubuntu 22.04.5, 6 GB for WSL; gcc 11.4.0, Python 3.10.12 |
| Dates | 27 and 28 December 2026 |
| Frozen files | `check-frozen-s1.sh` passes after the last run; `s1.c`, `s1.h`, `tests.c`, `adversarial.c`, `claims.c` are those of `main` |

## Hashes

| file | SHA-256 |
|---|---|
| core.glon (the source) | `8a0a50c7682c6edd91e6f6241923c8df99712d8b15f761c816a25e56b9674182` |
| stage 1 = stage 2 = stage 3 = what `reference.py` writes | `6762bf61eece230c3178c64f22d9b5e5d3965c2773996e5ad00b0b2e62e78cbb` |
| frozen S1, `OUT/glon` | `183bf8d960a376cae499ef8048e03ffd6e416361dabc2bad347a1b2c93d1c2e7` |
| frozen S1, `OUT/run/glon` | `1e1a5626e8774082b5ce11a33bbb505a2fc96d5ff8bca759fd78d5bcc49ca062` |
| fast S1, `OUT-fast/glon` | `ed5b0c2576dec19fa5b179a6a8d558bde090f1b9f1ab80b990abfa7cbf20f5bc` |
| fast S1, `OUT-fast/run/glon` | `686d0ab1d4acb5df1a2a47fb3f60a1f56f452640c4d218ce351e7320c63a9cd9` |

"Frozen S1" is the interpreter built from the unchanged S1 sources. "Fast S1" is `experiments/s1-fast`, another interpreter for the same machine.

## Frozen S1

| part | result | seconds |
|---|---|---:|
| Build, with no Python on PATH | passed | 7 |
| Self-compile, with no Python on PATH | **passed**: 298 of 298 functions, 60,345 cells, stages 1 = 2 = 3; 5 programs give the same output, 4 are refused in the same words | 409 |
| `reference.py` against stage 2 | passed: the same file | 1 |
| `self/check-core.py` | passed: 27 functions callable, 271 closed, none left evaluated; all 5 planted faults noticed | 69 |
| `compare.py`, the repository's sources | passed: 46 sources the same (29 compiled, 11 in part, 6 refused) | 121 |
| `full.py`, compiled compiler | passed: 20 tables, 51 sources, 0 bad | 243 |
| `full.py`, evaluated compiler | **timeout** at `calls`, 6,000: the script's limit of 170 s for one source | 217 |
| the same, limit 900 s | passed: 20 tables, 51 sources, 0 bad | 568 |
| `modules/test.py`, seed 1 | passed: 897 values, 0 differ | 484 |
| `modules/test.py`, seed 14 | **timeout**: the script's limit of 600 s, after the 9 written cases had passed | 1,017 |
| the same, limit 3,000 s | passed: 912 values, 10 of 10 loadings, 0 differ | 212 |
| `modules/test.py`, seed 18 | **timeout**: as seed 14 | 868 |
| the same, limit 3,000 s | passed: 902 values, 10 of 10 loadings, 0 differ | 221 |
| `modules/packed.py` | passed: 4,930 values, 48 of 48 loadings, 0 differ | 41 |
| `sealed.py` | passed: recursion to depth 1,425 / 771 / 181 / 40; evaluated 40 / 27 / 10 / 40 | 51 |

The first runs shared the laptop with other heavy jobs, the later ones had less beside them. So the times say little about speed, and that is
also the likely reason why seeds 14 and 18 were quicker the second time. For the longer limits only the numbers 170 and 600 were replaced, in memory;
the scripts in the repository are as they were.

## Fast S1

All with the scripts' own limits.

| part | result | seconds |
|---|---|---:|
| Build | passed | 7 |
| `full.py`, evaluated compiler | passed: 20 tables, 51 sources, 0 bad | 169 |
| `modules/test.py`, seed 1 | passed: 897 values, 0 differ | 75 |
| `modules/test.py`, seed 14 | passed: 912 values, 0 differ | 68 |
| `modules/test.py`, seed 18 | passed: 902 values, 0 differ | 71 |
| `modules/packed.py` | passed: 4,930 values, 0 differ | 14 |
| `sealed.py` | passed: the same depths as on frozen S1 | 10 |

**Not run on fast S1 here:** the self-compile, `check-core.py`, `compare.py`, and `full.py` with the compiled compiler. They passed on frozen S1.

With seed 1, on both interpreters, 4 of the 10 loadings ran compiled code and 6 said why they refused the module. A refusal is accounted for, but compares nothing compiled.

## Neither interpreter: Lean 4

73 theorems, none with `sorry`; 175 pieces of code the same as the compiler writes; 1,000 random programs with 2,485 functions, 0 differ. 96 seconds with the setup.

To repeat it: [MILESTONE.md](MILESTONE.md).

## The 27 functions that stay interpreted

The core is compiled; its driver (`driver.glon`: files, arguments, the report) is not. `self/interpreted` lists the 27 functions, and `check-core.py` checks that list.

## Still open

- **No one else has reproduced it.** The same builder wrote it and ran this. An independent run is still missing.
- Native Windows has not been tried with this commit.
- How deep a source may be nested: see MILESTONE.md, "Limits".
- No large application has been compiled with it.
- The tables are nearly full for the compiler itself: 46,260 of 48,000 instructions, 298 of 320 functions.
