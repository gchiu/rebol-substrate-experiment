# OpenKTG capability audit for functional surfaces

**Backend:** `8c8f82c2ae01133370e649bbc05916e7aceecadd`
**Adapter:** GCS-12 experimental copy, no OpenKTG engine source changes.
**Scope:** Phase A capability audit only; no new graph operator was added.

## Existing vocabulary

The adapter exposes `flat`, `gradient`, `noise`, `cells`, `glyph`, `transform`,
`tile`, `blend` (multiply/add/screen/over), `blur`, `distort`, `normals`,
`bump`, `colourise` and `glowrect`. `glyph` supports only `g` and `R`.

## Capability matrix

| Capability | Status | Notes |
|---|---|---|
| Rectangular masks | Supported | `glowrect` with `nx/ny`, `size_x/size_y`; rounded corners are built in. |
| Rounded rectangular masks | Supported | `glowrect` is the primary rounded-panel primitive. |
| Layer composition | Supported | Node inputs and `blend`; DAG up to 32 nodes. |
| Colour gradients | Supported | Two-stop `gradient` and `colourise` (low/high only). |
| Alpha blending | Adapter/output alpha exists | Textures are RGBA; GCS-11/12 display uses opaque sampling. No dedicated alpha-mask composition node. |
| Additive/multiply/screen/over | Supported | `blend` modes; `amount` mix. |
| Inner/outer bevels | Not a dedicated operation | Expressible approximately as nested `glowrect` low/high edge bands plus `normals`/`bump`; no true bevel/inner-bevel operator. |
| Recessed panel edges | Expressible | Nested `glowrect` + `bump`; this is how the Phase A prototypes build recesses. |
| Repeating fasteners | Expressible with recipe | `glowrect` dot grids; `cells` creates broad regions, not discrete bolts. |
| Directional/fractal noise | Supported | `noise` band-limited, normalized, octaves; `transform` can stretch noise for directional grain. |
| Repeated vents/grilles | Supported | `glowrect` slat grids and `tile`; `vent-grille` GCS-7 recipe. |
| Mirrored decorative elements | Not supported | No mirror/symmetry operator; `transform` can only scale/rotate/translate. |
| Emissive masks | Not supported as texture emission | Colour can be bright, but there is no emission channel; GCS-11 uses unshaded geometry (`OR_SCREEN`/`OR_LIGHT`). |
| Reusable subgraphs | Not supported | Graphs cannot reference another graph as a subgraph; nodes can reference earlier nodes only. |
| Texture composition/references | Partial at app level | A material can reference one display graph (and one normal graph), but graphs cannot be composed by reference. |
| Different texture sizes | Adapter extension implemented | 32/64/128/256 square sizes accepted; output, texture upload and retained-bytes accounting use graph size. OpenKTG engine is unchanged. |
| Non-square textures | Not supported | `OktgGraph.size` is a single dimension; adapter allocates square images. |
| Multiple resolutions in one scene | Supported with extension | GCS-12 functional scene uses 256/128/64; resolution.scene uses 32/64/128/256. |
| Multi-stop colour ramps | Not exposed | `colourise` is two-stop; `ColorRemap` exists upstream but not in adapter catalogue. |
| Threshold/step/curve | Not supported | Documented GCS-7 gap. |
| Normal-map binding in renderer | Not implemented | `normals` data can be generated, but display textures are the only bound maps in this demo. |
| PBR channels | Not supported | One RGBA display texture; no roughness/metalness/AO channels. |

## Changes made in GCS-12

Only a **bounded adapter resolution extension** was added:

- `OktgGraph.size` is honoured for 32, 64, 128 and 256 square images.
- Buffer allocation, glyph geometry, blur scratch, generation, hashing and
  retained-byte accounting use the graph size.
- Host parsing accepts power-of-two sizes from 32 to 256; texture upload and
  image dimensions are size-aware.
- The OpenKTG dependency, frozen S1, graph vocabulary and scene grammar are
  otherwise unchanged.

This was required by the requested resolution/memory experiment. No bevel,
mirror, subgraph, alpha-mask, non-square or emissive-mask extension was added;
those remain proposals and would need separate approval.

## Reusable recipe approach

Functional surfaces are authored as immutable OpenKTG graphs plus palette/
material selection. Reuse is at the **recipe/scene level**: a graph can be
loaded by multiple materials, and the same operations/layer grammar can be
reused in new graphs. There is no runtime subgraph reference, so the current
prototypes repeat the panel/inset/edge pattern rather than nesting a shared
subgraph. This is a documented limitation, not a new core construct.

## Recommended next extensions (not implemented)

1. A reusable **panel-frame** subgraph/reference with parameterised inset, edge
   width and fastener spacing.
2. True bevel/inner-bevel or edge-normal composition.
3. Non-square graph sizes.
4. Dedicated alpha/emissive mask composition, with a renderer decision about
   emission.
5. A multi-stop colour ramp and threshold/curve operator.
6. A small subgraph library for vents, fastener rings, keypads and hazard bands.

Do not add these as incidental fixes; each changes the material vocabulary and
needs visual/resource validation.
