# GCS-12 Phase A — functional surface prototypes

**Status:** Phase A recipes, previews, resolution experiment and Windows texture
demo implemented. Phase B geometry-versus-texture comparison has **not**
started; stop for visual assessment. No frozen S1, parser, evaluator, GC,
memory-map, architecture or object-spec change.

Branch: `glon-gcs12-functional-textures`
Base: GCS-11 `d17d655`

## Catalogue

Eight original OpenKTG display recipes. They deliberately reuse operations and
the panel/inset/edge grammar rather than adding a new graph engine primitive.

| ID | Functional surface | Size | Nodes | Recipe text | Linux hash |
|---|---|---:|---:|---:|---|
| `func-bulkhead` | Reinforced bulkhead with recessed plate fields and fastener dots | 256² | 12 | 955 B | `1f678546` |
| `func-machinery-face` | Machinery face with slats, service panel and indicator LEDs | 256² | 15 | 1164 B | `96011c5d` |
| `func-equipment-rack` | Electronic rack with repeated bays, rail frame and LED rows | 128² | 16 | 1229 B | `04e1caff` |
| `func-control-panel` | Control panel with recessed modules, green/amber buttons and light strip | 256² | 19 | 1453 B | `83f325a7` |
| `func-container-face` | Cargo container with frame, vertical ribs, corner bolts and identification mark | 128² | 15 | 1103 B | `e48d6608` |
| `func-maintenance-hatch` | Maintenance hatch with nested frame, handle and fastener ring | 64² | 14 | 1106 B | `2e4787aa` |
| `func-vent-shutter` | Ribbed ventilation shutter with frame and directional relief | 64² | 9 | 723 B | `a5c58c6a` |
| `func-indicator-panel` | Dark indicator panel with green/amber lamps and light strip | 64² | 15 | 1166 B | `352285bf` |

Total graph-definition text: **8,899 B**. The recipes use flat, glowrect, noise,
cells, glyph, transform, tile, blend, colourise, normals, bump and distort
where appropriate. No QUOD image is used.

### Preview artifacts

- `materials/previews/oktg-*.png`: generated native-size textures.
- `materials/previews/contact-sheet.png`: all eight, nearest-neighbour enlarged.
- `evidence/demo/functional-demo-grid.png`: all eight applied to simple cubes.
- `evidence/demo/functional-demo-closeup.png`: one surface close-up.
- `evidence/resolution/`: 32/64/128/256 comparison and 1:1 native pixels.

## Design notes

- **Bulkhead:** two nested rounded panel fields, restrained noise, corner
  fastener dots, normals/bump relief. No baked room light.
- **Machinery face:** two chassis panels, horizontal service slats, a small
  raised service bar and green/amber lamps. Geometry is still needed for the
  machine silhouette in a real object.
- **Rack:** repeated bays and rail grid with a high-contrast LED row; this is
  the first attempt at replacing many small rack boxes with one face texture.
- **Control panel:** rounded module bays, recessed screen/button fields,
  green/amber indicator grids and a central light strip.
- **Container:** orange industrial face with vertical ribs, corner reinforcement
  and an abstract `R` identification mark (not a QUOD logo).
- **Hatch:** nested frame, centre handle and fastener dots; intended for a
  small access panel where a few boxes would otherwise be added.
- **Vent shutter:** repeated horizontal slats with a vertical frame; a compact
  substitute for many slat boxes.
- **Indicator:** near-black housing with small green/amber lamps and a light
  strip; bright colour is reserved for the indicators.

Localised bevel shading is baked into the texture as an edge/relief cue. The
room/environment lighting remains separate; the demo cube uses no room light
bake.

## Resolution experiment

Two recipes (`bulkhead`, `control panel`) were generated at 32, 64, 128 and
256² (8 graphs, **696,320 B** total), with identical graph text apart from the
size token. Native-pixel comparison:
`evidence/resolution/resolution-native-1to1.png`.

| Result | Observation |
|---|---|
| 32² | Only the coarsest panel blocks survive; usable for tiny lamp strips/icons, not a large wall. |
| 64² | Panel count and major bevels readable; small fasteners/LEDs become coarse. |
| 128² | Good balance for most equipment faces and repeated modules. |
| 256² | Clearly better close-up edges/fasteners; appropriate for hero bulkhead/control/machinery faces. |

Recommendation: 256² for hero surfaces viewed close; 128² for general equipment
and containers; 64² for small hatches, vents and indicators; 32² only for tiny
strips or atlas cells. Non-square strips would be better for hazard bands,
light strips and vent slats, but the adapter currently supports square sizes
only.

## Resource measurements

| Metric | Functional catalogue | Resolution scene |
|---|---:|---:|
| Graphs | 8 | 8 |
| Retained OpenKTG texture | **966,656 B** | **696,320 B** |
| Recipe text | 8,899 B | 9,664 B |
| Linux prepare / generation | 66.5 / 66.1 ms | 60.9 / 60.0 ms |
| Windows prepare / generation | 58.7 / 58.4 ms | 47.4 / 47.3 ms |
| Peak intermediate | 2,101,248 B | 2,101,248 B |
| Scratch max | 384 B | 288 B |

The functional catalogue is **33.5%** of the accepted GCS-11 2,883,584 B
texture budget, a saving of **1,916,928 B** while adding five more distinct
surface recipes. CPU retained bytes are reported; uploaded GPU bytes are the
same RGBA dimensions; mipmap overhead is not instrumented. Imported models are
not used by this experiment.

## Verification

- Linux `--oktg-test` functional/resolution PASS, repeated identical.
- Windows `--oktg-test` functional/resolution PASS, repeated identical.
- Cross-platform hashes differ (OpenKTG/platform floating point, as in GCS-11);
  within-platform determinism is the acceptance criterion.
- Windows demo packaged and launched with no arguments; all eight textures
  loaded (128/256/64 dimensions); actual Windows grid and close-up rendered.
- No architecture, object, collision or GCS-11 scene file was changed.
- GCS-12 host copied from GCS-11; frozen S1 and GCS-7/GCS-9 checks remain to be
  run before commit.

## Visual limitations

- These are first-pass prototypes, not a final art pass. Bulkhead/hatch tend
  bright; rack modules remain subtler than the reference; container marking is
  an abstract `R`.
- No true bevel/inner-bevel, multi-stop ramp, mirror, subgraph reference,
  non-square texture, alpha mask or emissive texture channel exists.
- Fasteners/LEDs are repeated glowrect grids, not individually placed decals;
  `cells` creates broad regions rather than discrete screws.
- The demo applies textures to simple cube quads; it is not a game-integration
  pass and does not replace Phase B object comparisons.

## Phase B — not started

The next step is the approved geometry-versus-texture comparison for an
equipment cabinet, machinery unit and console. Do not start it until the project
owner has assessed these Phase A surfaces. Phase B must preserve dimensions,
placement, collision and behaviour, and must measure geometry/triangles,
preparation, memory and rendering for both versions.
