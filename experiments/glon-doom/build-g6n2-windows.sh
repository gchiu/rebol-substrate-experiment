#!/bin/sh
# Cross-build and package the G6N.2 door collision/LOS broadphase Windows build.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$HERE/../.." && pwd)
ZIG=${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}
SDL_MINGW=${SDL2_MINGW:-$ROOT/.deps/SDL2-2.30.9/x86_64-w64-mingw32}
if [ ! -f "$SDL_MINGW/lib/libSDL2.dll.a" ]; then
    ALT=/mnt/d/repos/glon-worktrees/glon-avp-g6d-win/.deps/SDL2-2.30.9/x86_64-w64-mingw32
    if [ -f "$ALT/lib/libSDL2.dll.a" ]; then SDL_MINGW=$ALT; fi
fi
[ -x "$ZIG" ] || { echo "missing Zig: $ZIG" >&2; exit 1; }
[ -f "$SDL_MINGW/lib/libSDL2.dll.a" ] || { echo "missing SDL2 MinGW libs: $SDL_MINGW" >&2; exit 1; }
make -C "$HERE" windows WIN_CC="$ZIG cc -target x86_64-windows-gnu" WIN_SDL="$SDL_MINGW"

DIST="$ROOT/dist/g6n2/windows"
rm -rf "$DIST"
mkdir -p "$DIST/experiments/glon-doom/assets/doors" \
         "$DIST/experiments/glon-doom/assets/space/source" \
         "$DIST/experiments/glon-doom/assets/audio/sfx" \
         "$DIST/jupyter"
cp "$HERE/build-win/doom.exe" "$DIST/doom.exe"
cp "$SDL_MINGW/bin/SDL2.dll" "$DIST/SDL2.dll"
SDL_ROOT=$(CDPATH= cd -- "$SDL_MINGW/.." && pwd)
cp "$SDL_ROOT/LICENSE.txt" "$DIST/SDL2-LICENSE.txt"
cp "$ROOT/jupyter/prelude.glon" "$DIST/jupyter/prelude.glon"
cp "$HERE"/doom.glon "$HERE"/g6n-auto.glon "$HERE"/objects.glon "$HERE"/raw-wall.glon "$DIST/experiments/glon-doom/"
cp "$HERE"/assets/doors/*.rgb "$DIST/experiments/glon-doom/assets/doors/"
cp "$HERE"/assets/space/*.rgb "$HERE"/assets/space/README.md "$DIST/experiments/glon-doom/assets/space/"
cp "$HERE"/assets/space/source/* "$DIST/experiments/glon-doom/assets/space/source/"
cp "$HERE"/assets/audio/ambient_loop.wav "$DIST/experiments/glon-doom/assets/audio/"
cp "$HERE"/assets/audio/sfx/*.wav "$DIST/experiments/glon-doom/assets/audio/sfx/"
cp "$HERE"/assets/audio/SOURCE.txt "$DIST/assets-audio-SOURCE.txt"
cp "$HERE"/assets/audio/sfx/SOURCE.txt "$DIST/assets-audio-sfx-SOURCE.txt"
cp "$HERE"/run-g6n2.bat "$DIST/run-g6n2.bat"
cp "$HERE"/README-G6N2.txt "$DIST/README-G6N2.txt"

mkdir -p "$ROOT/dist/g6n2/evidence"
rm -rf "$ROOT/dist/g6n2/evidence/g6n2" "$ROOT/dist/g6n2/evidence/g6n1" "$ROOT/dist/g6n2/evidence/g6n"
cp -r "$HERE/evidence/g6n2" "$ROOT/dist/g6n2/evidence/g6n2"
cp -r "$HERE/evidence/g6n1" "$ROOT/dist/g6n2/evidence/g6n1"
cp -r "$HERE/evidence/g6n" "$ROOT/dist/g6n2/evidence/g6n"
cp "$HERE"/G6N2-BROADPHASE-REPORT.md "$HERE"/G6N1-DOOR-PROXIMITY-AUDIO-REPORT.md \
   "$HERE"/G6N-AUTOMATIC-DOORS-REPORT.md "$HERE"/G6M-CONSTRUCTION-RECIPES.md \
   "$ROOT/dist/g6n2/"
echo "Windows distribution: $DIST"
