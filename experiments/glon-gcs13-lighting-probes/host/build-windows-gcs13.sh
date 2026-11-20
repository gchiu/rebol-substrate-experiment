#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EXP="$(cd "$HERE/.." && pwd)"
ZIG="${ZIG:-/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig}"
RAYLIB_WIN="${RAYLIB_WIN:-/tmp/raylib-win}"
RAYLIB="$RAYLIB_WIN/raylib-5.5_win64_mingw-w64"
OUT="$HERE/build-win-gcs13"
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
  "$DIST/glon-root/experiments/glon-gcs13-lighting-probes"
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
"$ZIG" c++ -target x86_64-windows-gnu -O2 -static -o "$DIST/glon-gcs13.exe" \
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
mkdir -p "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/specs" \
  "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/scenes" \
  "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/assets" \
  "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/licenses"
cp "$EXP/specs/spaceship-gcs13.glon" "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/specs/"
cp "$EXP/scenes/cargo-gcs13.gcs" "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/scenes/"
cp -a "$EXP/assets/quod" "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/assets/quod"
cp "$EXP/licenses/CC0-1.0.txt" "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/licenses/"
cp "$EXP/assets/quod/PROVENANCE.md" "$DIST/glon-root/experiments/glon-gcs13-lighting-probes/assets/quod/PROVENANCE.md"
cp "$HERE/run-gcs13-bay.bat" "$HERE/run-gcs13-direct.bat" "$DIST/"
cp "$HERE/README-GCS13-BAY.txt" "$DIST/README-GCS13-BAY.txt"
cp "$EXP/GCS13-LIGHTING-EXPERIMENT.md" "$EXP/README.md" "$DIST/" 2>/dev/null || true
mkdir -p "$DIST/evidence/comparison"
for f in GCS13-direct-probe-combined.png GCS13-windows-direct-probe-combined.png GCS13-windows-check.png; do
  cp "$EXP/evidence/comparison/$f" "$DIST/evidence/comparison/" 2>/dev/null || true
done
mkdir -p "$DIST/evidence/windows/frames"
cp "$EXP/evidence/windows/launcher-noargs.txt" "$DIST/evidence/windows/" 2>/dev/null || true
for f in "$EXP/evidence/windows/frames/"*; do
  cp "$f" "$DIST/evidence/windows/frames/" 2>/dev/null || true
done
for d in state-off state-ao-only state-ao-full; do
  cp -a "$EXP/evidence/comparison/$d" "$DIST/evidence/comparison/" 2>/dev/null || true
done
cp "$EXP/evidence/measurements.txt" "$DIST/" 2>/dev/null || true
cp "$EXP/evidence/tests/"*.txt "$DIST/" 2>/dev/null || true
rm -f "$DIST/glon-gcs13.pdb" "$DIST/glon_raylib_host.lib"
echo "packaged $DIST"
