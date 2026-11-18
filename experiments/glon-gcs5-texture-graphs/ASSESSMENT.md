# GCS-5 assessment

## Result

**Complete as a bounded prototype.** The host builds deterministic 256² RGBA
textures from data-driven DAGs, caches identical graphs, assigns them through
scene materials and renders them in one-room and multi-room scenes. A new graph
created after freeze loaded unchanged and passed material/scene tests.

## Rendering and content path

The GCS-3 geometry and GCS-4 textured-mesh path are retained. The host parses
`texture`/`node`/`output` graph records, evaluates RGBA8 images on CPU into a
bounded cache, uploads them after raylib context creation and draws surfaces
with repeat-aware UVs via `rlgl` textured quads. No shader, external font or
asset pipeline was added.

## Operations and format

Nine operations: solid, noise, gradient, glyph, transform, tile, blend,
colourise and emboss. The glyph source is a 16-byte embedded 8×8 bitmap subset
(`g`, `R`), authored for this experiment with no external font/licence
dependency. See `TEXTURE-GRAPH-OPS.md` and `texture-ops.json`.

Limits: 4 graphs/scene, 16 nodes/graph, size 64..256, node references only to
earlier IDs, one output/graph, 8 cached graph recipes. Invalid/forward refs,
cycles (via forward refs), duplicate IDs, missing inputs/textures, bad ranges,
unsupported ops and malformed records are rejected before evaluation.

## Determinism and cache

`scene-texture-graph.gcs`:
- materials 3, graph cache 3; graph hashes `414a5e18`, `f1264c25`, `86d9fec5`.
- prepare 19.645 ms, generation 18.480 ms; 3 × 262,144 CPU bytes.
- repeated material test produced identical hashes.

`scene-graph-cache.gcs`: 2 distinct cached graphs, one duplicate hit
(`graph_hits=1`); graph ids 0 and 2 hashes `414a5e18`, `86d9fec5`.

`scene-graph-stages.gcs`:
- glyph source `0cb83fc5`; transformed glyph `23f71f1d`; tiled pattern
  `3f092045`; final embossed/colourised graph `a89a7b8e`.

Fixed GCS-4 hashes remain unchanged in `scene-material-test.gcs`: `a3031153`,
`d6cd7614`, `1ab09b52`. Graph generation is startup-only; cross-platform pixel
identity is not claimed.

## Visual evidence

- `evidence/graph-stages/graph-0.png` — source glyph mask.
- `graph-1.png` — transformed glyph.
- `graph-2.png` — repeated pattern.
- `graph-3.png` — composed, embossed and colour-mapped material.
- `evidence/graph/` — room, door, reload and material close-ups.
- `evidence/multiroom-graph/` — both rooms with graph materials.
- `evidence/graph-accept/` — post-freeze alternate graph.

Visual weaknesses: obvious tiling/repetition, hard nearest-neighbour aliasing,
stretched surfaces at grazing angles, flat lighting and baked rather than normal-
mapped relief. The stage images are deliberately raw to make composition
inspectable; the room views show the same patterns mapped to geometry.

## No-code acceptance

Frozen before creating `scene-graph-accept.gcs`:
- executable `2aec51888bf505b6f314f75afa2f338d570d51a07d10fcd1860f15454d97353c`
- host C `2caa35e28220aef9b5783c268ffb98b1619c85ffec6554fe57ee2e83674b9dc4`
- `host-components.glon` `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`
- freeze file `NO-CODE-FREEZE.txt`.

The post-freeze graph used a transformed `R` glyph, an independent seeded-noise
branch, a shared tiled intermediate, repeat 2.5, colour mapping and emboss.
Result: graph hash `f0757881`, `MATERIAL PASSED`, `SCENE ... PASSED`, loader
`43316->43316`; frozen hashes were rechecked unchanged. Evidence:
`evidence/graph-accept/`, `evidence/nocode.txt`.

## Performance

Five runs each, same machine/session; draw/scene-load medians:

| Scene | Draw | Scene load | Config |
|---|---:|---:|---:|
| GCS-4 fixed materials (`scene-material-accept`) | 12.188 ms | 29.348 ms | 7,716 B |
| GCS-5 3-graph room (`scene-texture-graph`) | 12.163 ms | 50.791 ms | 7,716 B |
| GCS-5 2-room 3-graph scene | 12.228 ms | 42.168 ms | 8,168 B |
| GCS-5 post-freeze graph room | 11.739 ms | 28.763 ms | 7,716 B |

Graph startup generation is ~11–20 ms for these scenes; steady-state draw is
essentially the same as fixed GCS-4 materials in this run, so no frame-rate
improvement is claimed. Executable size 1,759,112 bytes vs GCS-4 1,745,880
(+13,232 B, +0.76%). Loader stays 43,316 cells; each cached graph image is
262,144 bytes CPU and an equal-size GPU estimate. Peak evaluation workspace is
bounded by 16 nodes × 262,144 B ≈ 4 MiB per graph.

Full numbers: `evidence/performance.txt`.

## Limits / decisions for later

- Graphs are host-only; no executable graph language inside Glon.
- Fixed 256² resolution; no mipmaps/filter tuning, texture arrays or atlas.
- No shader/normal-map/real dynamic light; emboss is baked.
- No graph animation, state-dependent material switching or per-room material
  overrides.
- Obvious repeat/aliasing and stretched wall UVs remain.
- No Windows build or graphical execution; no cross-platform pixel claim.
- Local commits only: no push, merge, tag, release or deployment.
