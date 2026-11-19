# Industrial material palette — inspection and coexistence

**Status:** implemented for the industrial cargo bay milestone; no new OpenKTG
graphs. The existing eight GCS-11 graphs are shared across four palettes.
Clean palettes 0–2 and the accepted GCS-7 recipes are unchanged.

## Catalogue inspection

The GCS-11 scene already carries exactly eight display graphs at 256×256 RGBA:
`panel-offwhite`, `panel-lightgrey`, `panel-coolgrey`, `floor-nonslip`,
`ceiling-diffuser`, `trim-metal`, `door-armoured` and `vent-grille`. Two of them
(`door-armoured`, `vent-grille`) are reused verbatim from the accepted GCS-7
library. The retained RGBA budget is 2,097,152 B (8 × 262,144 B), and the host's
graph cap is eight.

The accepted GCS-7 library also provides eight provenance-backed industrial
candidates: `steel-brushed`, `aluminium-machined`, `steel-corroded`,
`paint-worn`, `floor-industrial`, `bulkhead-recessed`, `door-armoured` and
`vent-grille` (display + auxiliary normal graph each). Each display graph costs
262,144 B retained; using auxiliary normals would add the same again. The
GCS-11 host does not currently bind normal maps.

## Mapping used for the cargo bay

| Industrial surface | Implementation | Why |
|---|---|---|
| Brushed steel / machined aluminium | `trim-metal` (graph 5) | Existing low-contrast brushed metal; reused for wall panels, ribs, beams, pipe brackets, duct flanges and light housings. |
| Heavy structural steel / recessed bulkheads | `door-armoured` (graph 7) | Existing dark armoured panel texture; used for the industrial ceiling and wall backing/trim, with geometry providing the recesses. |
| Industrial floor / non-slip | `floor-nonslip` (graph 3) + `floor-grate` object | Existing dark non-slip floor; grate objects add open metal slats without a new texture. |
| Ventilation grilles | `vent-grille` (graph 6) | Existing GCS-7 grille; used for wall vents and as the industrial crate/rack texture. |
| Removable equipment access panels | Phase A panel/access geometry + `trim-metal` / `door-armoured` | The existing recessed access-panel construction is reused; no new recipe. |
| Yellow/black hazard markings | Flat `OR_HAZARD` yellow + `OR_DARK` geometry | No hazard-stripe texture was generated; flat geometry keeps the 2 MiB texture budget unchanged. |
| Restrained wear | `door-armoured` texture + dark flat accents | No corrosion or baked wear; the worn/rusted GCS-7 recipes were deliberately not used. |
| Emissive indicators / displays | Existing unshaded `OR_SCREEN` / `OR_LIGHT` geometry | Screens, console UI and the amber industrial-light diffusers are emissive geometry, not emissive textures. |
| Structural ribs, frames, service runs | `structural-rib`, `structural-beam`, `pipe-run`, `vent-duct`, `industrial-light` objects | Reusable geometry definitions; Glon places them in the cargo spec. |
| Equipment zones | `hazard-marker` objects + existing machinery/cabinets/lockers | Hazard markers are flat floor geometry; no room-specific C code. |

The cargo bay therefore uses four of the existing eight graphs (`trim-metal`,
`door-armoured`, `floor-nonslip`, `vent-grille`) in different roles. Palette 3
maps:

| Palette | wall | panel | ceiling | floor | door | trim | vent |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 clean off-white | 0 | 1 | 4 | 3 | 7 | 5 | 6 |
| 1 clean light-grey | 1 | 0 | 4 | 3 | 7 | 5 | 6 |
| 2 clean cool-grey | 2 | 2 | 4 | 3 | 7 | 5 | 6 |
| 3 industrial | 7 | 5 | 7 | 3 | 7 | 5 | 6 |

The numbers are material-slot ids, not new graphs. Palette 3 uses
`door-armoured` for the wall backing/ceiling and `trim-metal` for the wall
panels/trim; palette 0–2 keep their approved mappings. The same eight textures
are shared; there are no duplicated graph images.

## Measured resource use

- Unique material graphs: **8** (unchanged).
- Graph-definition bytes in `scenes/spacecraft.gcs`: **3,907 B** total
  (per graph: 409, 410, 409, 616, 411, 372, 573, 707 B).
- Material/surface declaration lines: 15 lines, **631 B**.
- Retained OpenKTG textures: **2,097,152 B** (8 × 256×256×4).
- Imported Kenney console texture (Phase B): **1,048,580 B**.
- Total retained texture bytes: **3,145,732 B**.
- Additional industrial texture memory: **0 B**.
- Material generation (Linux/WSLg, 8 graphs): **66.7–78.0 ms** over the measured
  runs; `--oktg-test` reported prepare 72.451 ms / generation 71.822 ms.
- Peak OpenKTG intermediate allocation: **2,101,248 B** (unchanged).

No capacity, graph cap or texture budget was raised. The industrial look comes
from palette remapping, reusable geometry and flat-color detail, not from a
larger material library.

## OpenKTG limitations encountered

The GCS-7 review already documents missing operators: threshold/step/curve,
multi-stop color ramps, controlled domain warp, richer anisotropic/fBm noise,
pattern/brick/bevel and normal blending/curvature. In this experiment the
relevant gaps were:

- no mirrored-bitmask/decal operator;
- no dedicated bevel/inner-bevel/drop-shadow operator;
- no first-class emissive texture region;
- no hazard-stripe recipe.

These were **not** extended. Recesses, fasteners, grates, pipe brackets and
hazard bands are geometry; wear/variation comes from the existing metal and
non-slip graphs. Yellow/black markings use a flat lit color role, not a texture.
This keeps material generation and lighting independent.

## Future industrial palette proposal (not adopted)

If the manual review finds the current industrial palette too limited, the
smallest justified expansion is two or three additional 256×256 display graphs:

1. `floor-industrial` (existing GCS-7 recipe) — stronger plate/floor identity.
2. `bulkhead-recessed` (existing GCS-7 recipe) — deeper panel/bulkhead seams.
3. `steel-brushed` (existing GCS-7 recipe) or a new hazard-stripe recipe.

Measured cost: 262,144 B per display graph.

- 2 graphs: +524,288 B → OpenKTG 2,621,440 B (2.5 MiB), graph cap 10.
- 3 graphs: +786,432 B → OpenKTG 2,883,584 B (2.75 MiB), graph cap 11.

Either requires an explicit graph-cap/retained-budget increase and approval; it
was **not** adopted here. Auxiliary normal graphs would double the added bytes
and are not supported by the current host shader. This proposal is recorded for
review, not treated as implemented.

## Coexistence and preservation

- The six GCS-11 clean recipes and both reused GCS-7 recipes are byte-identical
  to the accepted files; no material definition was replaced or edited.
- The cargo bay uses the same eight graphs at a different palette mapping, so
  clean and industrial surfaces coexist in one scene with one material cache.
- Clean-room screenshots are pixel-identical to the approved Phase B correction
  except the laboratory doorway, which now reveals the industrial cargo bay
  beyond. No clean surface, object or material changed.
- No OpenKTG operator, colour ramp, bevel, texture format or graph cap changed.
