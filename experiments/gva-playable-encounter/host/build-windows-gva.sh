#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
OUT="$HERE/build-win-gva"
DIST="$EXP/dist/windows/gva"
if [ ! -x "$ZIG" ]; then echo "Zig not found: $ZIG" >&2; exit 2; fi
if [ ! -f "$RAYLIB/lib/libraylib.a" ]; then
  mkdir -p "$RAYLIB_WIN"
  curl -L --fail -o "$RAYLIB_WIN/raylib.zip" \
    https://github.com/raysan5/raylib/releases/download/5.5/raylib-5.5_win64_mingw-w64.zip
  unzip -q -o "$RAYLIB_WIN/raylib.zip" -d "$RAYLIB_WIN"
fi
rm -rf "$DIST"
mkdir -p "$OUT" "$DIST/glon-root/jupyter" \
  "$DIST/glon-root/experiments/glon-gcs11-materials" \
  "$DIST/glon-root/experiments/gva-playable-encounter"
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
"$ZIG" c++ -target x86_64-windows-gnu -O2 -static -o "$DIST/glon-gva.exe" \
  "$OUT/glon_raylib_host.o" "$OUT/r0_s1_session.o" "$OUT/r0_s1_runtime.o" \
  "$OUT/r0_s1_g1a_live.o" "$OUT/r0_s1_g1a.o" "$OUT/r0_s1_show.o" "$OUT/s1.o" \
  "$OUT/oktg_adapter.o" "$OUT/gentexture.o" "$RAYLIB/lib/libraylib.a" \
  -lopengl32 -lgdi32 -lwinmm -lshell32 -luser32 -lole32
cp "$RAYLIB/LICENSE" "$DIST/RAYLIB-LICENSE.txt"
cp "$HERE/third_party/openktg/LICENSE" "$DIST/OPENKTG-LICENSE.txt"
cp "$ROOT/jupyter/prelude.glon" "$DIST/glon-root/jupyter/prelude.glon"
mkdir -p "$DIST/glon-root/experiments/glon-gcs11-materials/scenes"
cp "$ROOT/experiments/glon-gcs11-materials/world.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/world.glon"
cp "$ROOT/experiments/glon-gcs11-materials/arch.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/arch.glon"
cp -a "$ROOT/experiments/glon-gcs11-materials/assets" "$DIST/glon-root/experiments/glon-gcs11-materials/assets"
mkdir -p "$DIST/glon-root/experiments/glon-gcs12-functional-textures/assets"
cp -a "$ROOT/experiments/glon-gcs12-functional-textures/assets/quod" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/assets/quod"
mkdir -p "$DIST/glon-root/experiments/gva-playable-encounter/specs" \
  "$DIST/glon-root/experiments/gva-playable-encounter/scenes" \
  "$DIST/glon-root/experiments/gva-playable-encounter/assets" \
  "$DIST/glon-root/experiments/gva-playable-encounter/licenses"
cp "$EXP/specs/spaceship-quod.glon" "$DIST/glon-root/experiments/gva-playable-encounter/specs/"
cp "$EXP/scenes/cargo-quod.gcs" "$DIST/glon-root/experiments/gva-playable-encounter/scenes/"
cp -a "$EXP/assets/alien" "$EXP/assets/weapons" "$EXP/assets/audio" "$EXP/assets/scuttlers" "$EXP/assets/cocoons" "$EXP/assets/fonts" "$DIST/glon-root/experiments/gva-playable-encounter/assets/"
cp -a "$EXP/assets/quod" "$DIST/glon-root/experiments/gva-playable-encounter/assets/quod"
cp "$EXP/licenses/CC0-1.0.txt" "$EXP/licenses/CC-BY-4.0.txt" "$DIST/glon-root/experiments/gva-playable-encounter/licenses/"
cp "$EXP/gameplay.glon" "$DIST/glon-root/experiments/gva-playable-encounter/gameplay.glon"
cp "$HERE/run-gva.bat" "$HERE/run-gk1.bat" "$DIST/"
cp "$HERE/README-GVA.txt" "$DIST/README-GVA.txt"
cp "$EXP/README.md" "$EXP/GVA-ENCOUNTER.md" "$DIST/" 2>/dev/null || true
cp "$EXP/LICENSING-PROVENANCE.md" "$DIST/" 2>/dev/null || true
mkdir -p "$DIST/evidence/screens" "$DIST/evidence/tests"
cp "$EXP/evidence/screens/"*.png "$DIST/evidence/screens/" 2>/dev/null || true
cp "$EXP/evidence/tests/"*.txt "$DIST/evidence/tests/" 2>/dev/null || true
cp "$EXP/evidence/measurements.txt" "$DIST/" 2>/dev/null || true
rm -f "$DIST/glon-gva.pdb"
echo "packaged $DIST"
