# translate.py in Glon (experimental)

`../s1-aot/translate.py` turns S1 code into C for the ahead-of-time backend. This is the same translator written in
Glon. It gives the same C, byte for byte, but for the 16 digits that name a translation (see below). It does not need
`translate.py`. Nothing uses it by default; `translate.py`, `aot.py` and S1 are unchanged.

## Running it

    ./bootstrap.sh OUT                                       about a minute; makes OUT/translate-glon
    GLON=OUT/translate-glon ./translate-glon FILE.h --evaluator IMAGE [NAME=IMAGE ...]
    GLON=OUT/translate-glon ./translate-glon FILE.h --programs FILE

`translate-glon` has the command line of `translate.py`. It needs `sh` (on Windows, Git Bash) and a Glon built with the file and loop modules on the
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

### The name of a translation

Line 3 of a translation names it: `#define S1_AOT_ID "..."`. `translate.py` hashes the images and its own text. The first
version here had to read `translate.py` for that. Now a translation is named by its content: the first 16 digits of the SHA-256
of the file with those 16 digits left out. So

- the Glon translator reads nothing but the images,
- the name can be checked from the file alone: `sed '3s/"[0-9a-f]*"/""/' FILE.h | sha256sum`,
- the same C has the same name, whoever made it, and any change of a digit changes the name,
- Lean's check is unchanged. It asks for 16 hex digits there and never said more of them.

It costs a second pass over the text, 0.2 to 0.3 s in native code.

`reference.py` runs `translate.py`, unmodified, and gives its file the name of its content. Everything else in the file is
`translate.py`'s own, so Python stays an independent reference. `reference.py --check` checks names.

**`aot.py check` still has the old rule** and calls a file with the new name stale. Taking the new rule into the toolchain would
be a small change of `translate.py` and new names for the files made with it. That has not been done.

## Results

| Question | Result | Where |
|---|---|---|
| Same C? | `reference.py` and the Glon translator: 7 recipes (the translator is one), 9 profiles, 640 random programs, 600 files of random cells, all identical; both refuse the same 12 bad inputs | `compare.py`, `results/compare.txt` |
| Lean? | `prove-blocks.sh`, unchanged, on 16 files made by the Glon translator: every block as proved | `results/proof.txt` |
| On frozen S1? | All 7 recipes and a smaller random set, identical | `results/compare-frozen.txt` |
| Bootstrap? | See below | `bootstrap.sh`, `results/bootstrap.txt` |
| On Windows? | See below | `replay.py`, `results/windows.txt` |
| Are mistakes noticed? | 15 of 15 put in on purpose | `check-mistakes.py`, `results/mistakes.txt` |

**What Lean says here.** It checks each generated file, not the Glon program that wrote it. That is also how it treats
`translate.py`. It says nothing of the name. It accepts a file with a leader too few, which is only slower. For those,
the comparison with `translate.py` is the check.

### Bootstrap

1. Frozen S1 runs Glon, which loads the translator and writes down its own code: 18,177 cells.
2. The translator, on frozen S1, translates that code: 1,204 blocks.
3. A C compiler makes a native translator of the result.
4. The native translator translates the same code, and gives the same file.
5. The program compiled from that file equals the first one, byte for byte.

Neither `translate.py` nor the fast interpreter runs in these steps. `reference.py` then gives the same file too.

### Speed and memory

Linux cloud machine, GCC -O2, best of 5, whole process (`bench.py`, `results/bench-cloud.txt`).

| Translated | translate.py | Glon, frozen S1 | Glon, fast interpreter | Glon, native evaluator | Glon, all native |
|---|---|---|---|---|---|
| fib | 0.058 s | 10.3 s | 7.0 s | 1.66 s | 0.85 s |
| json | 0.063 s | 12.7 s | 8.3 s | 1.92 s | 0.94 s |
| glon (2 applications) | 0.078 s | 12.7 s | 8.8 s | 1.88 s | 0.95 s |
| the translator itself | 0.065 s | 13.7 s | 9.4 s | 2.22 s | 1.06 s |
| Most memory | 19 to 20 MB | 11 MB | 11 MB | 11 MB | 11 MB |

Native code makes the Glon translator about 12 to 14 times faster than on frozen S1. It is still 12 to 16 times slower than Python, and
uses a little over half the memory. Building a whole program takes over 10 s, most of it in the C compiler.

**What AOT reaches.** It compiles Glon's evaluator and the masm. The ordinary Glon stays data that the evaluator
walks, and that is where the remaining time goes. Going much further
needs a compiler from Glon to masm, or more of the translator in masm.

### Windows

On Windows 11 the bootstrap gave the same file as on Linux, byte for byte. 94 inputs kept from the Linux comparisons gave the same results,
from the Glon translator and from Python (`replay.py`, `results/windows.txt`). The native translator took 1.16 s to
translate itself, frozen S1 22.2 s and `translate.py` 0.22 s. The programs were native, but the compiler was Zig run in WSL: a compiler that
itself runs on Windows has not been tried.

## Limits

- 131,064 cells of images in one run, 8,191 blocks, code up to address 20,480, and 130,000 bytes of C for one block.
  `translate.py` takes 65,535 blocks and has no other limit. Beyond a limit the Glon translator stops and writes no file.
- With the translator loaded, 1,791 cells of the profile's code space are left.
- Not tried on 32-bit cells or with the browser build.

## What Glon lacked

- **Integers have 60 bits**, and S1's cells 64. Cells of an image therefore stay in arrays and never become Glon values.
- **No AND, OR, XOR or shifts.** SHA-256 is done with arithmetic and two tables of 65,536 cells.
- **No arrays of cells.** They are made from strings with masm, as `../glon-deflate/f2buf.glon` does.
- **At most 511 forms in a source**, so the translator is in five files.
- **No program arguments.** `translate-glon` writes a small Glon file that makes the call.
