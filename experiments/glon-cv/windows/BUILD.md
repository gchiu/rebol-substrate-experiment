# Building the Windows package

On Linux or WSL, in a clone of
https://github.com/gchiu/rebol-substrate-experiment that is at the tag of the
release:

    git fetch origin ci/gv-port-1-windows-demo
    python3 -m venv /tmp/glon-build && . /tmp/glon-build/bin/activate
    pip install ziglang==0.13.0 zstandard
    python3 experiments/glon-cv/windows/build.py

It needs Python 3.12, git, sh and about 1 GB, takes about a minute, and writes
`build/glon-cv-windows/glon-cv-windows-x64.zip`. It prints the zip's SHA-256.
Every file in it, and with the same zlib the zip itself, is the same each time.
`SHA256SUMS.txt` in the package lists the files' checksums.

## What goes in

| Part | From |
|---|---|
| `bin/glon_demo_4m.exe` | commit `80fd6a01` (branch `ci/gv-port-1-windows-demo`), the project's Windows port of the host. The files and the profile are those `view/Makefile` uses for `glon_demo_4m`. One change is applied: the pixel surfaces (`view/PIXEL-SURFACE.md`), as this branch made them after `c3868d6` |
| Compiler | Zig 0.13.0's C compiler, from PyPI, for `x86_64-windows-gnu` |
| Headers, import libraries and DLLs | the conda-forge packages in `packages.lock`, each with its SHA-256. Only DLLs the program needs, directly or through another DLL, are copied |
| `glon/view`, `glon/demo`, `glon/jupyter` | the same commit as the program, with the same change |
| `glon/experiments/glon-cv` | the last commit that changed it, as committed |

The options that differ from the Makefile's: no debug information, the Windows
GUI subsystem (no console window), SDL's own `main` wrapper left out
(`SDL_MAIN_HANDLED`), and a 2 MB stack, which is MSYS2's default. The link time
in the program's header is set to 0, so that builds can be compared.

The Makefile's documented route is MSYS2 UCRT64 with `make -C view
build/glon_demo_4m`. It builds the same sources, but MSYS2 does not keep old
package versions together, so it cannot be repeated exactly.

## Updating the libraries

`packages.lock` has one line a package: SHA-256 and URL. It was resolved for
win-64 with micromamba (`sdl2=2.30.10 cairo pango libjpeg-turbo`, conda-forge)
on 24 December 2026. SDL2 is held at 2.30.10: later conda-forge packages of
that name are the SDL2 interface on top of SDL3.
