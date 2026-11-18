# GCS-5 — composable procedural texture graphs

This experiment extends GCS-4 with a bounded, deterministic host-side DAG for
procedural textures. Graphs combine compact source/operation records into
materials used by the existing GCS-2/GCS-3 room scenes and GCS-4 material
mapping. Glon component behaviour and the frozen S1 substrate are unchanged.

## What was added

- Graph parser and validator with topological ordering, bounded size/node
  counts, reference and parameter checks.
- CPU evaluator with `solid`, `noise`, `gradient`, `glyph`, `transform`, `tile`,
  `blend`, `colourise` and `emboss`.
- Embedded 8×8 project-authored glyph source for `g` and `R`.
- Graph texture cache and material type `graph`, plus repeat-aware UV extent.
- Scene-driven graph materials on walls, floors, ceilings, doors, beds and
  panels, including multi-room scenes.
- Deterministic hashes, negative validation tests, stage image export and
  post-freeze no-code acceptance.

The host owns parsing, evaluation, caching, texture upload and rendering. Glon
still owns doors, switches, lights, timing, obstruction and links.

## Build and run

```sh
make -C experiments/glon-gcs5-texture-graphs -j2
cd experiments/glon-gcs5-texture-graphs

make test                         # all GCS-1..GCS-5 tests
./build/glon-gcs5 --material-test scene-texture-graph.gcs
./build/glon-gcs5 --material-test scene-graph-cache.gcs
./build/glon-gcs5 --multi-test scene-multiroom-graph.gcs

GCS_CONFIG=scene-texture-graph.gcs ./build/glon-gcs5
GCS_CONFIG=scene-multiroom-graph.gcs ./build/glon-gcs5
GCS_CONFIG=scene-graph-accept.gcs ./build/glon-gcs5

./build/glon-gcs5 --graph-dump scene-graph-stages.gcs evidence/graph-stages
GCS_CONFIG=scene-texture-graph.gcs ./build/glon-gcs5 --shots evidence/graph
```

Raylib 5.5 is built in `/tmp`; no GPU shader path is used.

## Graph and material syntax

See `TEXTURE-GRAPH-OPS.md` for the operation catalogue and `texture-ops.json`
for a machine-readable form. Minimal example:

```text
texture 0 size=256
node 0 op=solid colour=28,34,38,255
node 1 op=glyph char=g scale=8
node 2 op=transform input=1 sx=3.0 sy=0.5 rotation=35
node 3 op=tile input=2 nx=8 ny=6
node 4 op=noise seed=42 frequency=16
node 5 op=blend a=3 b=4 mode=multiply amount=0.2
node 6 op=emboss input=5 strength=0.8 dir=diag
node 7 op=colourise input=6 low=28,34,38 high=130,145,155
output node=7
material 0 type=graph texture=0 repeat=2.0
surface wall material=0
```

Node references must point to earlier IDs. `repeat` is metres per texture and
affects host UVs only; graph pixels and physics are unchanged. Documents:
`SCENE-FORMAT.md`, `MATERIAL-FORMAT.md`, `HOST-ABI.md`,
`COMPONENT-ABI.md`.

## Evidence

- `evidence/graph/` — graph-material room and close-ups.
- `evidence/multiroom-graph/` — graph materials in the existing two-room scene.
- `evidence/graph-stages/` — source glyph, transformed glyph, tiled pattern and
  final embossed/colourised graph.
- `evidence/graph-accept/` — post-freeze alternate graph room.
- `evidence/performance.txt`, `evidence/test.txt`, `evidence/material-test.txt`,
  `evidence/nocode.txt`, `NO-CODE-FREEZE.txt`.

## Scope limits

No shader materials, animated graphs, external bitmaps/fonts, general expression
language, new Glon syntax, collision changes, Windows build or production
content pipeline. Graphs are bounded to 256² RGBA and 16 nodes. Repetition,
aliasing and flat lighting remain visible; baked emboss is not a normal map.
