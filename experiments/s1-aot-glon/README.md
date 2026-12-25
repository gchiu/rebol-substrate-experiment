# translate.py in Glon (experimental)

`../s1-aot/translate.py` turns S1 code into C for the ahead-of-time backend. This is the same translator written in
Glon. It gives the same C, byte for byte. Nothing uses it by default; `translate.py`, `aot.py` and S1 are unchanged.

## Running it

    ./bootstrap.sh OUT                                       about 40 s; makes OUT/translate-glon
    GLON=OUT/translate-glon ./translate-glon FILE.h --evaluator IMAGE [NAME=IMAGE ...]
    GLON=OUT/translate-glon ./translate-glon FILE.h --programs FILE

`translate-glon` has the command line of `translate.py`. It needs `sh` and a Glon built with the file and loop modules on the
`server-https` profile. Python is needed only for the comparisons below.

## How it is made

| File | |
|---|---|
| `cells.glon` | masm: arrays of whole cells, decimal text, the inner part of SHA-256 |
| `text.glon` | the state, and the C text of what a block does |
| `blocks.glon` | each instruction, where blocks start and end, which are equal |
| `write.glon` | the hash, and the file |
| `translate.glon` | reading images, and the words to call |

The decisions are ordinary Glon. Masm, Glon's assembler, only moves cells and bytes. No C was added for the translator;
`frozen_dump.c` belongs to the bootstrap.

It differs from `translate.py` inside in two ways. It goes through each block twice, first for its end and then for its text, so it
keeps no text. It also recognises a block that an earlier image already gave before going through it again.

**The hash that names a translation includes the text of `translate.py`.** To give the same file, the Glon translator reads
`translate.py` as data. It does not run it. If the Glon translator ever became the main one, that rule would have to change.

## Results

| Question | Result | Where |
|---|---|---|
| Same C? | 7 recipes (the translator is one), 9 profiles, 640 random programs, 600 files of random cells, all identical; both refuse the same 12 bad inputs | `compare.py`, `results/compare.txt` |
| Lean? | `prove-blocks.sh`, unchanged, on 16 files made by the Glon translator: every block as proved | `results/proof.txt` |
| On frozen S1? | All 7 recipes and a smaller random set, identical | `results/compare-frozen.txt` |
| Bootstrap? | See below | `bootstrap.sh`, `results/bootstrap.txt` |
| Are mistakes noticed? | 14 of 14 put in on purpose | `check-mistakes.py`, `results/mistakes.txt` |

**What Lean says here.** It checks each generated file, not the Glon program that wrote it. That is also how it treats
`translate.py`. It says nothing of the hash. It accepts a file with a leader too few, which is only slower. For those,
the comparison with `translate.py` is the check.

### Bootstrap

1. Frozen S1 runs Glon, which loads the translator and writes down its own code: 18,320 cells.
2. The translator, on frozen S1, translates that code: 1,212 blocks.
3. A C compiler makes a native translator of the result.
4. The native translator translates the same code, and gives the same file.
5. The program compiled from that file equals the first one, byte for byte.

Neither `translate.py` nor the fast interpreter runs in these steps. `translate.py` then gives the same file too.

### Speed and memory

Linux cloud machine, GCC -O2, best of 7 (frozen and fast: best of 2), whole process (`bench.py`, `results/bench-cloud.txt`).

| Translated | translate.py | Glon, frozen S1 | Glon, fast interpreter | Glon, native evaluator | Glon, all native |
|---|---|---|---|---|---|
| fib | 0.060 s | 6.8 s | 4.4 s | 0.83 s | 0.57 s |
| json | 0.066 s | 8.2 s | 5.4 s | 0.93 s | 0.69 s |
| glon (2 applications) | 0.089 s | 9.2 s | 5.8 s | 0.99 s | 0.70 s |
| the translator itself | 0.070 s | 9.1 s | 6.0 s | 1.02 s | 0.77 s |
| Most memory | 19 to 21 MB | 11 MB | 11 MB | 11 MB | 11 MB |

Native code makes the Glon translator about 12 to 13 times faster than on frozen S1. It is still 8 to 11 times slower than Python, and
uses a little over half the memory. Building a whole program takes over 10 s, most of it in the C compiler.

**What AOT reaches.** It compiles Glon's evaluator and the masm. The ordinary Glon stays data that the evaluator
walks, and that is where the remaining time goes: a translation of one cell takes 0.03 s in all. Going much further
needs a compiler from Glon to masm, or more of the translator in masm.

## Limits

- 131,064 cells of images in one run, 8,191 blocks, code up to address 20,480, and 130,000 bytes of C for one block.
  `translate.py` takes 65,535 blocks and has no other limit. Beyond a limit the Glon translator stops and writes no file.
- With the translator loaded, 1,648 cells of the profile's code space are left.
- Not tried on Windows, on 32-bit cells, or with the browser build.

## What Glon lacked

- **Integers have 60 bits**, and S1's cells 64. Cells of an image therefore stay in arrays and never become Glon values.
- **No AND, OR, XOR or shifts.** SHA-256 is done with arithmetic and two tables of 65,536 cells.
- **No arrays of cells.** They are made from strings with masm, as `../glon-deflate/f2buf.glon` does.
- **At most 511 forms in a source**, so the translator is in five files.
- **No program arguments.** `translate-glon` writes a small Glon file that makes the call.
