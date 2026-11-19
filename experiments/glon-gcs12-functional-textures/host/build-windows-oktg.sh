#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
OUT="$HERE/build-win-oktg"
DIST="$EXP/dist/windows-oktg"
mkdir -p "$OUT" "$DIST/glon-root/jupyter" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/scenes"
if [ ! -x "$ZIG" ]; then echo "Zig not found: $ZIG" >&2; exit 2; fi
cd "$HERE"
for f in r0_s1_session r0_s1_runtime r0_s1_g1a_live r0_s1_g1a r0_s1_show s1; do
  "$ZIG" cc -target x86_64-windows-gnu -O2 -std=c17 -I"$ROOT" -c "$ROOT/$f.c" -o "$OUT/$f.o"
done
"$ZIG" cc -target x86_64-windows-gnu -O2 -std=c17 -I"$ROOT" -I. -I"$RAYLIB/include" -c glon_raylib_host.c -o "$OUT/glon_raylib_host.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -std=c++11 -fwrapv -I. -Ithird_party/openktg -c oktg_adapter.cpp -o "$OUT/oktg_adapter.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -std=c++11 -fwrapv -w -Ithird_party/openktg -c third_party/openktg/gentexture.cpp -o "$OUT/gentexture.o"
"$ZIG" c++ -target x86_64-windows-gnu -O2 -static -o "$OUT/glon-gcs12-oktg.exe" \
  "$OUT/glon_raylib_host.o" "$OUT/r0_s1_session.o" "$OUT/r0_s1_runtime.o" "$OUT/r0_s1_g1a_live.o" \
  "$OUT/r0_s1_g1a.o" "$OUT/r0_s1_show.o" "$OUT/s1.o" "$OUT/oktg_adapter.o" "$OUT/gentexture.o" \
  "$RAYLIB/lib/libraylib.a" -lopengl32 -lgdi32 -lwinmm -lshell32 -luser32
cp "$OUT/glon-gcs12-oktg.exe" "$DIST/glon-gcs12-oktg.exe"
cp "$ROOT/jupyter/prelude.glon" "$DIST/glon-root/jupyter/prelude.glon"
cp "$EXP/scenes/functional.gcs" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/scenes/functional.gcs"
cp "$EXP/scenes/resolution.gcs" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/scenes/resolution.gcs"
echo "packaged $DIST"
