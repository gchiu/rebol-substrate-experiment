# GCS-11 industrial cargo bay

**Status:** implemented and automatically verified on Linux/WSLg and Windows
interop. A self-contained Windows demonstration is packaged. Physical Windows
playtesting by the project owner is pending and is not claimed.

**Implementation:** `5b35b63`. **Baseline:** `ad504bc` (Phase B rendering
correction), branch `glon-gcs11-materials`. Phase C is not started.

## Result

The seven-room spaceship now contains two deliberately different interiors
built from the same Glon vocabularies:

- bridge, medical, laboratory, storage, engineering and crew retain the
  approved clean GCS-11 surfaces and objects;
- the cargo bay is an industrial compartment selected by **palette 3** in the
  Glon spec, populated with reusable industrial detail objects and existing
  cargo/equipment objects.

The differences come from Glon-authored data: the cargo room palette, the
object rows in `specs/spaceship.glon`, and reusable object definitions. The
host has no cargo-bay-specific construction algorithm. No new C room layout,
furniture placement or material recipe is hardcoded.

## Architecture and material selection

- Cargo room record changes palette 2 → 3. No descriptor layout, parser,
  evaluator, GC, memory map or frozen S1 file changes.
- Palette 3 maps existing graphs: wall/ceiling `door-armoured`, wall
  panels/trim `trim-metal`, floor `floor-nonslip`, vents `vent-grille`.
- The same eight OpenKTG graphs are shared by four palettes (three clean, one
  industrial); no texture is duplicated and no graph is added.
- See `INDUSTRIAL-MATERIALS.md` for the catalogue inspection, measured budget
  and the unadopted future-palette proposal.

## Reusable industrial detail vocabulary

Eight new procedural object definitions extend the catalogue; all retain the
existing record fields (type, room, position, yaw, uniform scale, finish,
flags), collision and resource-reuse semantics.

| Type | Definition | Default W×D×H (m) | Collision half (m) | Parts |
|---|---|---|---:|---:|
| 11 | Structural beam | 2.40×0.22×0.24 | 1.20×0.12 | 8 |
| 12 | Structural rib | 0.22×0.24×2.80 | 0.12×0.13 | 9 |
| 13 | Pipe run | 2.00×0.40×0.50 | 1.00×0.20 | 13 |
| 14 | Vent duct | 2.00×0.40×0.40 | 1.00×0.20 | 12 |
| 15 | Industrial light | 1.20×0.28×0.14 | 0.60×0.14 | 7 |
| 16 | Storage rack | 1.60×0.60×2.00 | 0.80×0.30 | 14 |
| 17 | Hazard marker | 1.20×0.40×0.02 | 0.60×0.20 | 5 |
| 18 | Floor grate | 1.20×0.80×0.03 | 0.60×0.40 | 11 |

Beams, ribs, pipes, ducts, lights, racks, hazard markers and grates are
reusable in any industrial room (engineering, machinery, storage). Their parts
include flanges, end plates, fasteners, hangers, brackets, grille slats,
casters/feet and recessed caps; hazard markings are flat yellow/black geometry,
not a texture. No imported model is used in the cargo bay; the one Phase B
Kenney console remains in the bridge for comparison.

## Cargo-bay composition

Room 5 is 10×10×5 m with the lab corridor entering on the −x wall. The route
from the entrance to the room centre is kept clear. Glon places **49 objects**
using 15 types:

- 8 structural ribs (170% scale, floor-to-ceiling, both long walls);
- 4 overhead beams, 2 pipe runs, 2 vent ducts, 4 industrial lights;
- 2 storage racks, 7 hazard markers, 3 floor grates;
- 9 cargo-crate instances (scaled/stacked), 2 machinery units, 2 equipment
  cabinets, 1 locker, 1 console, 1 chair, 1 wall screen.

The cargo bay therefore reuses 7 existing types and adds the 8 industrial
detail types. No cargo-container object type was required: existing crates are
scaled and stacked. The full ship has 84 object instances (35 clean, 49
industrial).

## Emitter capacity correction

The previous object emitter recursed once per object. At 84 objects the Glon
return stack was overrun and `arch/build-objects` failed (n=2099). The emitter
now writes ten records per recursion frame and `arch/emit-obj` is bounds-safe,
so the depth is bounded independently of the object count. This is a Glon
vocabulary robustness fix, not a memory-map change. The object block is 844
cells; no capacity was enlarged.

## Verification

- `ARCH_TEST` spaceship: 7 rooms, 6 connections, 7 components, 84 objects,
  architecture hash `22c8ce3a250dc639`, object hash `d4df022f51f6e413`,
  repeat-identical, collision/navigation PASS, host 4,168 B.
- Alternate and mixed specs remain `d7ee669ae9c59759` / `082fa02e0c2d1bb3`;
  object hash for the alternate remains `52a8e15fcab6a7eb`. Mixed has no
  objects and remains a procedural-annex regression.
- `--object-test`: 84 objects, 19 types, 19 definitions, 3,360 B object
  records; all malformed-field mutations rejected; dry coplanar audit reports
  **0** box-face pairs for all 18 procedural definitions. The audit now checks
  flat box faces only and ignores curved-primitive AABB contacts (documented in
  the output as `AUDIT_METHOD box_faces_only=1`).
- `--grid-test 10 10 42`: `WORLD_TEST ALL PASS` (1/10/100 rooms, 100/180/100,
  collision/navigation, descriptor reclamation, ten-iteration soak). The
  malformed-palette case now mutates to palette 4, since palette 3 is valid.
- `--scene-test scenes/spacecraft.gcs` and `--oktg-test` PASS; eight graph
  hashes unchanged; frozen S1 PASS at
  `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.
- `--render-diagnostic` reports GL vendor/renderer, near 0.05 / far 300,
  `GL_DEPTH_BITS=0` (known core-profile query quirk; GLFW default 24-bit), all
  four palette mappings and `unique_oktg_graphs=8`.
- Clean-room screenshots: Linux shots are pixel-identical to the approved
  Phase B correction for every clean view except `03-laboratory.png`, whose
  clean doorway now reveals the industrial cargo bay. Windows crops are
  identical for the medical/engineering/crew/screen/machinery/bed views; the
  bridge crops differ around the imported comparison console and chair (clean
  wall/floor/ceiling surfaces unchanged). See the two
  `clean-preservation.txt` files.
- Accepted corrections preserved: object UV repeat 0.45 m, object-only tints,
  world surface tinting unchanged, no coplanar regressions, near/far 0.05/300,
  correct depth path, normals/lighting unchanged, collision/navigation PASS.
- No unexpected geometry intersections observed in the diagnostic stationary
  and moved views or the cargo/clean screenshots.

## Measurements

Linux/WSLg, 1280×720, 600 frames:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Object parts |
|---|---:|---:|---:|---:|---:|---:|
| Surfaces, no objects | 8.685 | 10.499 | 115.1 | 995 | 11,940 | 0 |
| All objects, stationary | 13.608 | 15.301 | 73.5 | 1,796 | 21,728 | 885 |
| All objects, traversal | 13.597 | 15.251 | 73.5 | 1,796 | 21,728 | 885 |

Windows interop, 1280×720, 600 frames:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Object parts |
|---|---:|---:|---:|---:|---:|---:|
| Surfaces, no objects | 2.069 | 2.617 | 483.3 | 995 | 11,940 | 0 |
| All objects, stationary | 6.736 | 7.700 | 148.5 | 1,796 | 21,728 | 885 |
| All objects, traversal | 6.524 | 7.398 | 153.3 | 1,796 | 21,728 | 885 |

The counts are **box/geometry submissions and triangles**, not instrumented GPU
draw calls. The imported console is one `DrawModelEx` instance in the bridge;
procedural parts are submitted per part.

Construction/startup:

- Linux: object build 16.9–18.8 ms; material 66.7–78.0 ms; total startup
  538–559 ms; loader 46,595; heap 35,168; GC 2.
- Windows: object build 11.1–11.7 ms; material 63.7–66.7 ms; packaging launcher
  total 459.954 ms; loader 46,595; heap 35,168; GC 2; imported model load
  1.873–6.886 ms.
- No-object baseline: loader 46,579; heap 34,304; GC 1.

Memory and reuse:

- OpenKTG textures 2,097,152 B; imported model texture 1,048,580 B; total
  3,145,732 B. Industrial milestone adds **0 B** of texture.
- Host arrays 4,168 B (object records 3,360 B; no-object 808 B).
- 84 object instances from 19 definitions; cargo 49 instances from 15 types
  (7 existing + 8 new). Eight graphs shared by four palettes; no duplicates.
- Eight new object definitions consume 4,645 B of draw code and 288 B of
  `ObjectDef` entries in source; full host source diff from `ad504bc` is +165
  lines / −18 lines for this milestone.
- Glon source sizes: `arch.glon` 11,699 B, `world.glon` 7,581 B,
  `specs/spaceship.glon` 4,992 B; material scene 5,499 B (3,907 B of graph
  definitions).

Potential future optimisation recorded, not implemented: construct procedural
meshes once and share them across instances, or use GPU instancing. The
imported model's lower per-instance cost remains a reference; no mesh cache or
renderer optimisation was added because no defect required it and visual
vocabulary was the priority.

## 64 KB shooter reference

`daivuk-64kb-shooter-techniques.md` records the external techniques, their
relationship to Glon, supported/partial/unimplemented status and future
experiments. The industrial milestone applied the resource-reuse and
compact-definition lessons through reusable object definitions, palette
remapping and flat hazard geometry. It did not implement texture instruction
evaluation, probe lighting, model animation, procedural audio or a new VM, and
does not adopt the 64 KB executable target.

## Windows demonstration

- Launcher: `experiments/glon-gcs11-materials/dist/windows/run-gcs11.bat`.
- No-argument launcher verified through Windows interop: loaded seven rooms,
  84 objects, 19 types, the eight-graph material scene and the imported bridge
  console; total 459.954 ms.
- Walk from the bridge through the laboratory corridor into the cargo bay. The
  portals are open.
- Evidence: `evidence/industrial-cargo-bay/` (Linux shots, logs, diagnostics,
  audit, measurements) and `evidence/windows-industrial-cargo-bay/` (Windows
  shots, launcher, tests, logs). Clean/industrial comparison images include
  `00-bridge.png`, `03-laboratory.png`, `15-cargo-objects.png`,
  `22-cargo-structure.png`, `23-cargo-machinery.png`, `24-cargo-crates.png`,
  `25-cargo-equipment.png`, `26-cargo-transition.png`,
  `27-cargo-ceiling.png`, `28-cargo-hazard.png`.

## Limitations

- No new industrial OpenKTG recipe: the 2,097,152 B budget is exactly full.
  The industrial palette is a remap of existing graphs. A richer palette would
  require an approved budget/graph-cap increase (2–3 graphs, +524,288–786,432 B;
  proposal recorded, not adopted).
- Hazard stripes, grating, fasteners, bevel-like recesses and wear accents are
  geometry/flat colours rather than dedicated industrial textures.
- The industrial bay is deliberately dark metallic; visual balance is subject
  to the manual playtest.
- No PBR/normal-mapped shader; the imported console uses raylib's default
  unlit material shader.
- No mesh caching/instancing or renderer optimisation; 84 procedural instances
  are reconstructed per frame.
- No lighting probes, model animation, procedural audio, Phase C automatic
  furnishing, enemies, combat or Android work.
- Windows verification is interop/automated, not physical-playtest acceptance.

## Materials/lighting extension (current)

The approved follow-up milestone keeps the architecture, the 49 cargo objects
and all 19 object definitions, but expands the material budget and lighting:

- 8 → 11 OpenKTG display graphs; retained 2,097,152 → 2,883,584 B.
- Added `bulkhead-recessed`, `floor-industrial` and `steel-brushed` from the
  GCS-7 library, verbatim, no auxiliary normals.
- Palette 3 now selects bulkhead walls/ceiling, detailed deck floor and brushed
  metal trim; the old eight-graph mapping remains available when
  `GCS11_INDUSTRIAL_MATERIALS=0`.
- The cargo room uses four Glon-placed type-15 fixture lights, a 12×12 floor
  lighting grid, 17 occluders, ambient 0.32/0.34/0.38 and specular 0.16.
- Clean rooms/corridors retain the accepted path; the cargo surfaces render
  after clean objects to keep the clean state exact.

Four-state evidence: `evidence/industrial-lighting/accepted-baseline/`,
`materials-only/`, `lighting-only/` and `combined/`. Windows evidence:
`evidence/windows-industrial-materials-lighting/`. The regenerated baseline
was not used as evidence; the accepted `evidence/industrial-cargo-bay/` views
remain the baseline.

Combined measurements: 11 graphs / 2,883,584 B; Linux 15.595 ms / 64.1 FPS
stationary and 15.994 ms / 62.5 FPS traversal; Windows 6.955 ms / 143.8 FPS
stationary and 7.129 ms / 140.3 FPS traversal; 1,791 boxes, 21,944 triangles,
885 object parts; Windows launcher total 429.827 ms.

The old limitation "no new industrial OpenKTG recipe" is superseded: three
approved graphs are now reused. No new graph engine operator or normal-map
binding was added. See `INDUSTRIAL-MATERIALS.md` and
`LIGHTING-INVESTIGATION.md`.
