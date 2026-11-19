#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
OUT="$HERE/build-win-demo"
DIST="$EXP/dist/windows"
mkdir -p "$OUT" "$DIST/demo/previews"
if [ ! -x "$ZIG" ]; then echo "Zig not found: $ZIG" >&2; exit 2; fi
if [ ! -f "$RAYLIB/lib/libraylib.a" ]; then
  mkdir -p "$RAYLIB_WIN"
  curl -L --fail -o "$RAYLIB_WIN/raylib.zip" \
    https://github.com/raysan5/raylib/releases/download/5.5/raylib-5.5_win64_mingw-w64.zip
  unzip -q -o "$RAYLIB_WIN/raylib.zip" -d "$RAYLIB_WIN"
fi
"$ZIG" cc -target x86_64-windows-gnu -O2 -std=c17 \
  -I"$RAYLIB/include" -c "$HERE/functional_demo.c" -o "$OUT/functional_demo.o"
"$ZIG" cc -target x86_64-windows-gnu -O2 -static -o "$OUT/glon-gcs12-demo.exe" \
  "$OUT/functional_demo.o" "$RAYLIB/lib/libraylib.a" \
  -lopengl32 -lgdi32 -lwinmm -lshell32 -luser32
cp "$OUT/glon-gcs12-demo.exe" "$DIST/glon-gcs12-demo.exe"
cp "$HERE/run-gcs12.bat" "$DIST/run-gcs12.bat"
cp "$HERE/README-GCS12-WINDOWS.txt" "$DIST/README-GCS12-WINDOWS.txt"
cp "$RAYLIB/LICENSE" "$DIST/RAYLIB-LICENSE.txt"
cp "$EXP/demo/functional-demo.glon" "$DIST/demo/functional-demo.glon"
cp "$EXP/demo/previews/"*.png "$DIST/demo/previews/"
mkdir -p "$DIST/demo/scenes"
cp "$EXP/scenes/functional.gcs" "$EXP/scenes/resolution.gcs" "$DIST/demo/scenes/"
cp "$EXP/materials/catalogue.json" "$DIST/demo/catalogue.json"
cp "$EXP/materials/previews/contact-sheet.png" "$DIST/demo/contact-sheet.png"
cp "$EXP/evidence/demo/functional-demo-grid.png" "$DIST/demo/examples-grid.png"
cp "$EXP/evidence/demo/functional-demo-closeup.png" "$DIST/demo/examples-closeup.png"
echo "packaged $DIST"
