#!/usr/bin/env bash
# Cross-build the GCS-11 host with Zig for x86_64 Windows and package a
# self-contained runnable demonstration.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
OUT="$HERE/build-win"
DIST="$EXP/dist/windows"

if [ ! -x "$ZIG" ]; then
    echo "Zig not found: $ZIG" >&2
    exit 2
fi
if [ ! -f "$RAYLIB_WIN/raylib-5.5_win64_mingw-w64/lib/libraylib.a" ]; then
    mkdir -p "$RAYLIB_WIN"
    curl -L --fail -o "$RAYLIB_WIN/raylib.zip" \
        https://github.com/raysan5/raylib/releases/download/5.5/raylib-5.5_win64_mingw-w64.zip
    unzip -q -o "$RAYLIB_WIN/raylib.zip" -d "$RAYLIB_WIN"
fi
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
mkdir -p "$OUT" "$DIST/glon-root/jupyter" \
    "$DIST/glon-root/experiments/glon-gcs11-materials" \
    "$DIST/glon-root/experiments/glon-gcs11-materials/scenes"

cd "$HERE"
for f in r0_s1_session r0_s1_runtime r0_s1_g1a_live r0_s1_g1a r0_s1_show s1; do
    "$ZIG" cc -target x86_64-windows-gnu -O2 -std=c17 -I"$ROOT" -c "$ROOT/$f.c" -o "$OUT/$f.o"
done
"$ZIG" cc -target x86_64-windows-gnu -O2 -std=c17 \
    -I"$ROOT" -I. -I"$RAYLIB/include" -c glon_raylib_host.c -o "$OUT/glon_raylib_host.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -std=c++11 -fwrapv \
    -I. -Ithird_party/openktg -c oktg_adapter.cpp -o "$OUT/oktg_adapter.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -std=c++11 -fwrapv -w \
    -Ithird_party/openktg -c third_party/openktg/gentexture.cpp -o "$OUT/gentexture.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -static -o "$OUT/glon-gcs11.exe" \
    "$OUT/glon_raylib_host.o" "$OUT/r0_s1_session.o" "$OUT/r0_s1_runtime.o" \
    "$OUT/r0_s1_g1a_live.o" "$OUT/r0_s1_g1a.o" "$OUT/r0_s1_show.o" "$OUT/s1.o" \
    "$OUT/oktg_adapter.o" "$OUT/gentexture.o" "$RAYLIB/lib/libraylib.a" \
    -lopengl32 -lgdi32 -lwinmm -lshell32 -luser32

cp "$OUT/glon-gcs11.exe" "$DIST/glon-gcs11.exe"
cp "$RAYLIB/LICENSE" "$DIST/RAYLIB-LICENSE.txt"
cp "$HERE/third_party/openktg/LICENSE" "$DIST/OPENKTG-LICENSE.txt"
cp "$ROOT/jupyter/prelude.glon" "$DIST/glon-root/jupyter/prelude.glon"
cp "$EXP/world.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/world.glon"
cp "$EXP/arch.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/arch.glon"
mkdir -p "$DIST/glon-root/experiments/glon-gcs11-materials/specs"
cp "$EXP/specs/"*.glon "$DIST/glon-root/experiments/glon-gcs11-materials/specs/"
mkdir -p "$DIST/glon-root/experiments/glon-gcs11-materials/scenes"
cp "$EXP/scenes/spacecraft.gcs" \
    "$DIST/glon-root/experiments/glon-gcs11-materials/scenes/spacecraft.gcs"
mkdir -p "$DIST/glon-root/experiments/glon-gcs11-materials/assets"
cp -a "$EXP/assets/." "$DIST/glon-root/experiments/glon-gcs11-materials/assets/"
cp "$HERE/run-gcs11.bat" "$DIST/run-gcs11.bat" 2>/dev/null || true
cp "$HERE/README-WINDOWS.txt" "$DIST/README-WINDOWS.txt" 2>/dev/null || true
echo "packaged $DIST"
