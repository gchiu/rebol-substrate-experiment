# GCS-7 — acquired procedural material library

GCS-7 is a recipe-acquisition and translation stage over the frozen GCS-6
OpenKTG backend. It does not modify the texture engine, Glon source or frozen S1.
It provides eight provenance-backed material recipes, previews, a machine-readable
catalogue, three demonstration environments and an independent catalogue-authoring
test.

## Frozen engine

The independent executable is the GCS-6 build at
`/mnt/d/repos/glon-worktrees/glon-gcs6-openktg/experiments/glon-gcs6-openktg/build/glon-gcs6`
with SHA-256 `d0c02a0f...de805d`. See `ENGINE-FREEZE.txt` and
`tests/test_library.py`. No engine source was changed.

## Material library

`materials/catalogue.json` is the authoritative selector. Each material has:

```text
preview.png       generated with the frozen executable
normal.png        auxiliary normal-map data
recipe.gcs        standalone executable scene containing the graph/material
metadata.json     source, licence, hashes, resources, repeat, limitations
provenance.md     acquisition and translation record
test.txt          frozen-engine validation log
```

Approved identifiers:

- `steel-brushed`
- `aluminium-machined`
- `steel-corroded`
- `paint-worn`
- `floor-industrial`
- `bulkhead-recessed`
- `door-armoured`
- `vent-grille`

Every recipe uses 7–11 OpenKTG graph nodes and two 256² RGBA8 images (display +
auxiliary normal), under the GCS-6 limits. See `materials/catalogue.json` for
hashes, generation time, peak memory and repeat ranges.

## Scenes

- `scenes/clean.gcs` — clean laboratory/medical palette, 10×8×4 m.
- `scenes/worn.gcs` — worn industrial bay, 12×9×4.2 m.
- `scenes/ai-authored.gcs` — catalogue-selected comparison bay, 9×7×3.8 m.
- `scenes/ai-session.gcs` — independent authoring-session result, 9×7×3.8 m.

The clean/worn scenes reuse the same recipe graph blocks; no material is
re-generated per room. They use the frozen executable.

## Commands

```sh
cd experiments/glon-gcs7-material-library
make test
make regression
# previews/scenes (GCS6_BIN / GLON_ROOT can be overridden)
GCS_CONFIG=materials/steel-corroded/recipe.gcs "$GCS6_BIN" --shots evidence/material-steel-corroded
GCS_CONFIG=scenes/worn.gcs "$GCS6_BIN" --shots evidence/scenes-worn
```

`tools/inspect_ptex.py` reads source Material Maker graphs.
`tools/build_library.py` emits recipes/metadata. `tools/build_scene.py` assembles
catalogue-only scenes. `tools/check_tileability.py` reports edge metrics.

## Evidence

- `evidence/freeman-source-previews.png` — CC0 source previews.
- `evidence/translated-contact-sheet.png` — approved translated textures.
- `evidence/source-vs-translated-freeman.png` — source versus translation.
- `evidence/scene-comparison.png` — GCS-6 baseline, clean, worn and AI scene.
- `evidence/scenes-*/` — gameplay/close-up screenshots.
- `evidence/inspect-*.txt` — original source node/parameter dumps.
- `evidence/resource-summary.json`, `evidence/gcs6-regression.txt`,
  `evidence/frozen-s1.txt`.
- `ASSESSMENT.md`, `ACQUISITION.md`, `TRANSLATIONS.md`,
  `MISSING-OPERATORS.md`.

## Licensing

Source executable graphs: Freeman CC0, Material Maker examples MIT, Tuxalin
mathematics MIT, Farbrausch references public domain. Per-material licences and
attribution are in each `provenance.md` and `metadata.json`. No source bitmap is
used as a runtime texture. The Material Maker/Godot runtime was unavailable, so
no rendered original output is claimed for the example `.ptex` graphs.
