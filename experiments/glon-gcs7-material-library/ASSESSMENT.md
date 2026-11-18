# GCS-7 assessment

## Result

**Partial success, honestly bounded.** Eight approved recipes were translated into
the frozen GCS-6 OpenKTG vocabulary from existing published graphs/mathematics,
with provenance and licences recorded. All eight execute, have deterministic
hashes, fit the existing resource budgets, save/reload and render through the
same executable. The library is materially more varied than the GCS-6 examples,
but several translations are visibly approximate; this is not a claim of
photorealistic or source-identical results.

## Acquired sources

| Source | Files acquired | Licence | Use |
|---|---|---|---|
| Freeman's Library for Material Maker | 8 `.ptex`, 8 previews | CC0 | Steel_01, Rust_01, Paint_01, Iron_01 and rejected non-target materials |
| Material Maker examples | 5 `.ptex` | MIT | metal_pattern*, floor2 |
| Tuxalin procedural tileable shaders | GLSL math | MIT | grille/pattern translation |
| Farbrausch OpenKTG | demo.cpp/readme/licence | public domain | operator-combination reference |

W3TEXLIB/Werkkzeug3 `.k` resources were not extracted: no compatible runtime was
available. No entire authoring environment was imported. Details:
`ACQUISITION.md`, `references/`, `TRANSLATIONS.md`.

## Approved catalogue

| ID | Translation | Nodes | Recipe B | Hash | Peak B | Gen ms | Quality note |
|---|---|---:|---:|---|---:|---:|---|
| steel-brushed | partial Steel_01 | 10 | 2,061 | `1bc34c4a` | 1,576,960 | 38.8 | Directional grain reads; source curvature/quantize absent |
| aluminium-machined | approximation metal_pattern_2 | 10 | 2,086 | `0c3d0e12` | 1,576,960 | 39.6 | Fine machining grain; pattern graph not exact |
| steel-corroded | partial Rust_01 | 11 | 2,256 | `c4c1c3cc` | 2,101,248 | 52.1 | Rust/pitting reads; exposed-metal masks reduced |
| paint-worn | partial Paint_01 | 7 | 1,562 | `4ef9a5b1` | 2,101,248 | 25.9 | Painted blue-grey; hard chips/bevel unavailable |
| floor-industrial | approximation floor2 | 10 | 1,902 | `5196768c` | 1,576,960 | 23.8 | Plate grid with rivets; rounded bevels |
| bulkhead-recessed | partial metal_pattern | 9 | 1,769 | `9c928645` | 1,576,960 | 27.0 | Recessed panels; soft edges, limited hard seams |
| door-armoured | partial metal_pattern_3 | 9 | 1,749 | `3c6247ca` | 1,576,960 | 24.1 | Vertical reinforcement; simplified pattern |
| vent-grille | approximation Tuxalin patterns | 7 | 1,603 | `a9d4f75e` | 1,576,960 | 18.5 | Slot grid reads; not exact stairs/threshold math |

Normal-map hashes and full metadata are in `materials/catalogue.json`.

## Visual quality gate

**Accepted as useful:** steel-brushed, steel-corroded, aluminium-machined, and
vent-grille. They have a clear surface identity at gameplay distance and do not
read as obvious lettering.

**Accepted with major limitations:** floor-industrial, bulkhead-recessed,
door-armoured, paint-worn. They are recognisable as mechanical/painted surfaces,
but the available OpenKTG operators produce rounded/soft plate bevels and no hard
paint-chip/step masks. They are not presented as equivalent to the source
Material Maker renders.

**Rejected source candidates:** Concrete_01, Copper_01, Plastic_01, Wood_01.
They are not target spacecraft surfaces; their CC0 previews are retained only in
`evidence/rejected-source-candidates.png`. No generic "metal_pattern" example was
claimed as a finished recipe where its `pattern`/`bricks` nodes could not be
represented faithfully.

The floor close-up resembles padded/rounded plates rather than diamond tread; the
bulkhead/door panel edges are soft; paint-worn lacks sharp chipped substrate. These
are recorded as quality gaps, not hidden by pixel hashes.

## Original versus translated

Freeman CC0 previews are original rendered spheres under the author's lighting:
`evidence/source-vs-translated-freeman.png` shows source vs flat translated maps.
Differences include lighting/specular response, lack of source fBm/step/bevel
semantics and reduced color ramps. Material Maker example originals could not be
rendered without the Godot/Material Maker runtime; only source graphs and
parameters were obtained, so no pixel equivalence is claimed.

## Scenes and reuse

- `evidence/scenes-clean/` — clean lab, 10×8 m.
- `evidence/scenes-worn/` — worn industrial bay, 12×9 m.
- `evidence/scenes-ai-authored/` — catalogue-selected bay.
- `evidence/scenes-ai-session/` — independent authoring session.
- `evidence/scene-comparison.png` — GCS-6 baseline and GCS-7 results.

All scenes use 8 graphs and 2,097,152 retained RGBA8 bytes exactly (2 MiB),
with measured peak 1,576,960–2,101,248 B, under the GCS-6 8 MiB live budget and
2 MiB retained budget. Clean/worn reuse recipe graph blocks without per-room
regeneration. Repeat variation is within 0.5–8 m.

## Independent authoring test

A separate task agent with a restricted brief selected `bulkhead-recessed`,
`floor-industrial`, `door-armoured`, `paint-worn` and `vent-grille`, used exactly
8 graphs, omitted two auxiliary normals to meet the budget, assigned repeats
2.5/4.0/2.4/2.2/2.8/1.8, and produced `scenes/ai-session.gcs`. It validated with
the frozen executable (`PASSED`, loader 43,316) and rendered
`evidence/scenes-ai-session/`. Limitation: the agent had repository filesystem
access; the restriction was instruction-level, not a security boundary, and it
was not a different model.

## Resource verification

- All recipes: 256², 7–11 nodes, display+normal 524,288 retained bytes each.
- Main scene peaks: clean 1,576,960 B; worn 2,101,248 B; AI session 2,101,248 B;
  all 8 graphs, exactly 2 MiB retained.
- Cache: each scene 8 misses/0 hits; no cross-backend sharing; separate GCS-6
  caches remain unchanged.
- Tileability edge metrics in `evidence/tileability.json`; all report
  `edge-close` by the simple edge metric, but visual seam inspection is still
  required and not declared perfect.
- Engine freeze and GCS-6 regressions pass (`evidence/gcs6-regression.txt`,
  `evidence/frozen-s1.txt`).

## Missing operators and limitations

The acquired graphs need step/threshold/curves, multi-stop gradients, controlled
domain warps, richer fBm/noise, anisotropic noise, pattern/brick/bevel, and
normal blending; see `MISSING-OPERATORS.md` for ranking and implications. The
biggest visual gap is hard edge treatment, not the number of operators.

Remaining: actual normal-map shader lighting, PBR channel outputs, more exact
source reproduction, Windows execution, physical acceptance. No engine changes,
no new operators, no push/merge/tag/release.
