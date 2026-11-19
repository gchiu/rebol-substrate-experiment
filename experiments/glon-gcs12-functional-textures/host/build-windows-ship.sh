#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
OUT="$HERE/build-win-ship"
DIST="$EXP/dist/windows/bay"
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
  "$DIST/glon-root/experiments/glon-gcs12-functional-textures"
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
"$ZIG" c++ -target x86_64-windows-gnu -O2 -static -o "$DIST/glon-gcs12.exe" \
  "$OUT/glon_raylib_host.o" "$OUT/r0_s1_session.o" "$OUT/r0_s1_runtime.o" \
  "$OUT/r0_s1_g1a_live.o" "$OUT/r0_s1_g1a.o" "$OUT/r0_s1_show.o" "$OUT/s1.o" \
  "$OUT/oktg_adapter.o" "$OUT/gentexture.o" "$RAYLIB/lib/libraylib.a" \
  -lopengl32 -lgdi32 -lwinmm -lshell32 -luser32
cp "$RAYLIB/LICENSE" "$DIST/RAYLIB-LICENSE.txt"
cp "$HERE/third_party/openktg/LICENSE" "$DIST/OPENKTG-LICENSE.txt"
cp "$ROOT/jupyter/prelude.glon" "$DIST/glon-root/jupyter/prelude.glon"
mkdir -p "$DIST/glon-root/experiments/glon-gcs11-materials/scenes"
cp "$ROOT/experiments/glon-gcs11-materials/world.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/world.glon"
cp "$ROOT/experiments/glon-gcs11-materials/arch.glon" "$DIST/glon-root/experiments/glon-gcs11-materials/arch.glon"
cp -a "$ROOT/experiments/glon-gcs11-materials/assets" "$DIST/glon-root/experiments/glon-gcs11-materials/assets"
mkdir -p "$DIST/glon-root/experiments/glon-gcs12-functional-textures/specs" \
  "$DIST/glon-root/experiments/glon-gcs12-functional-textures/scenes" \
  "$DIST/glon-root/experiments/glon-gcs12-functional-textures/assets" \
  "$DIST/glon-root/experiments/glon-gcs12-functional-textures/licenses"
cp "$EXP/specs/spaceship-quod.glon" "$EXP/specs/spaceship-quod-simple.glon" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/specs/"
cp "$EXP/scenes/cargo-quod.gcs" "$EXP/scenes/cargo-procedural.gcs" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/scenes/"
cp -a "$EXP/assets/quod" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/assets/quod"
cp "$EXP/licenses/CC0-1.0.txt" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/licenses/"
cp "$EXP/assets/quod/PROVENANCE.md" "$DIST/glon-root/experiments/glon-gcs12-functional-textures/assets/quod/"
cp "$HERE/run-gcs12-bay.bat" "$DIST/run-gcs12-bay.bat"
cp "$EXP/README.md" "$EXP/RESOURCE-INTERFACE.md" "$EXP/RENDERING-COMPARISON.md" \
   "$EXP/RENDERING-CORRECTIONS.md" "$EXP/SIMPLIFIED-GEOMETRY.md" \
   "$EXP/LIGHTING-PROBE-PROPOSAL.md" "$EXP/LICENSING-PROVENANCE.md" \
   "$EXP/QUOD-REFERENCE-ANALYSIS.md" "$EXP/OPENKTG-CAPABILITY-AUDIT.md" "$DIST/"
cp "$EXP/materials/catalogue.json" "$EXP/evidence/measurements.txt" "$DIST/"
mkdir -p "$DIST/evidence/comparison"
cp "$EXP/evidence/comparison/A-B-C-contact-sheet.png" "$DIST/evidence/comparison/"
cp "$EXP/evidence/comparison/simplified-contact-sheet.png" "$DIST/evidence/comparison/"
cp "$EXP/evidence/comparison/C-correction-before-after.png" "$DIST/evidence/comparison/"
cp "$EXP/evidence/comparison/C-detailed-simple-contact-sheet.png" "$DIST/evidence/comparison/"
mkdir -p "$DIST/evidence/comparison/A" "$DIST/evidence/comparison/B" "$DIST/evidence/comparison/C" "$DIST/evidence/comparison/C-simple" "$DIST/evidence/comparison/windows/C"
cp -a "$EXP/evidence/comparison/C-corrected" "$EXP/evidence/comparison/B-corrected" \
      "$EXP/evidence/comparison/C-simple-corrected" "$EXP/evidence/comparison/B-simple-corrected" \
      "$DIST/evidence/comparison/"
for f in 15-cargo-objects.png 23-cargo-machinery.png 32-cargo-indicator.png; do
  cp "$EXP/evidence/comparison/A/$f" "$DIST/evidence/comparison/A/"
  cp "$EXP/evidence/comparison/B/$f" "$DIST/evidence/comparison/B/"
  cp "$EXP/evidence/comparison/C/$f" "$DIST/evidence/comparison/C/"
done
cp "$EXP/evidence/comparison/C/25-cargo-equipment.png" "$DIST/evidence/comparison/C/"
for f in 34-simple-cabinet.png 35-simple-machinery.png 36-simple-console.png; do
  cp "$EXP/evidence/comparison/C-simple/$f" "$DIST/evidence/comparison/C-simple/"
done
for f in 15-cargo-objects.png 23-cargo-machinery.png 32-cargo-indicator.png; do
  cp "$EXP/evidence/comparison/windows/C/$f" "$DIST/evidence/comparison/windows/C/"
done
mkdir -p "$DIST/evidence/comparison/windows/C-corrected"
for f in 15-cargo-objects.png 23-cargo-machinery.png 32-cargo-indicator.png \
         34-simple-cabinet.png 35-simple-machinery.png 36-simple-console.png; do
  cp "$EXP/evidence/comparison/windows/C-corrected/$f" "$DIST/evidence/comparison/windows/C-corrected/"
done
cp "$EXP/evidence/comparison/windows/launcher-noargs-final.txt" "$DIST/evidence/comparison/windows/"
rm -f "$DIST/glon-gcs12.pdb" "$DIST/glon_raylib_host.lib"
cp "$HERE/README-GCS12-BAY.txt" "$DIST/README-GCS12-BAY.txt"
echo "packaged $DIST"
