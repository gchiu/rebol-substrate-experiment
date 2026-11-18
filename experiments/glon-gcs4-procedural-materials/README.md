# GCS-4 — deterministic procedural materials

This experiment extends GCS-3 with host-generated procedural materials while
preserving Glon component behaviour, collision and the existing scene formats.

## What was added

- Three deterministic material families: brushed metal, industrial floor
  plating and illuminated control panels.
- `material` and `surface` records in `scene.gcs` / multi-room scene files.
- Bounded CPU generation and GPU texture cache (256×256 RGBA, max 8 recipes).
- Material application to room walls, floors, ceilings, doors, beds and switch
  panels.
- Cache cleanup on scene reload/close.

Glon still owns doors, switches, lights, timing and links. The raylib host owns
recipe parsing, pixel generation, textures, caching, binding and rendering.

## Build and run

Raylib 5.5 is built in `/tmp` (see `evidence/raylib-build.txt`).

```sh
make -C experiments/glon-gcs4-procedural-materials -j2
cd experiments/glon-gcs4-procedural-materials

# GCS-2/GCS-3 legacy compatibility
./build/glon-gcs4 --test
./build/glon-gcs4 --multi-test scene-multiroom.gcs

# GCS-4 material scenes
GCS_CONFIG=scene.gcs ./build/glon-gcs4
GCS_CONFIG=scene-control-room.gcs ./build/glon-gcs4
GCS_CONFIG=scene-multiroom.gcs ./build/glon-gcs4
GCS_CONFIG=scene-material-accept.gcs ./build/glon-gcs4

# deterministic material tests and screenshots
make test
make shots
make shots-multi
GCS_CONFIG=scene-material-accept.gcs ./build/glon-gcs4 --shots evidence/acceptance-material
```

## Materials

See `MATERIAL-FORMAT.md` and `SCENE-FORMAT.md`. Sample records:

```text
material 0 type=brushed-metal seed=42 base=105,112,118 grain=horizontal frequency=6 strength=0.18 scratches=1
material 1 type=floor-plate seed=17 base=60,66,70 plate=16 seam=0.08 wear=0.15
material 2 type=control-panel seed=99 base=20,28,32 grid=20 indicator=0,220,180 density=0.18 glow=1.3
surface wall material=0
surface floor material=1
surface door material=0
surface bed material=2
surface panel material=2
```

## Evidence

- `evidence/medical/`, `evidence/control/`, `evidence/multiroom/` — material
  scenes and close-ups.
- `evidence/baseline-gcs3/medical-flat.png` — untextured GCS-3 comparison.
- `evidence/acceptance-material/` — post-freeze alternate material room.
- `evidence/test.txt`, `evidence/material-test.txt`, `evidence/performance.txt`,
  `evidence/nocode.txt`.

## Scope limits

No GPU shader materials, external bitmap assets, dynamic material animation,
new Glon syntax, collision changes or Windows build are included. Material
parameters are intentionally bounded.
