# GCS-11 — spacecraft materials, objects and industrial environment

Base: accepted GCS-10 baseline `25b38e2`. Branch: `glon-gcs11-materials`.

**Status:** Phase A approved by Windows playtest. Phase B was implemented and
then visually corrected after playtest; the corrected Phase B demonstration is
visually approved. The industrial cargo bay milestone is implemented and
automatically verified on Linux/WSLg and Windows interop. The approved GCS-11
materials/lighting extension is now implemented with eleven OpenKTG graphs,
expanded industrial materials and a bounded cargo lighting profile. It is
packaged for manual visual assessment; physical playtesting is pending and is
not claimed. Phase C (automatic room furnishing) is not implemented. No frozen
S1, parser, evaluator, GC or memory-map change.

## Phase A — spacecraft surfaces

The GCS-10 seven-room spaceship geometry is retained. The GCS-11 host replaces
the flat textured room boxes with a clean spacecraft interior: off-white,
light-grey and cool-grey panel fields; recessed seams; removable access panels
with fasteners; restrained metallic trim; dark non-slip floors; ceiling
diffusers and luminous strips; vents; full-height portal frames; and corridor
floors, walls, ceilings and centre lighting. Placement is deterministic from
room ID, palette and architecture; no C room layout is hardcoded.

## Phase B — reusable spatial objects

Objects are a reusable host catalogue selected and placed by Glon. The host
owns procedural definitions; Glon owns composition, placement, orientation,
scale and finish. `arch/objs` uses:

```text
[ type room x y z rotation scale material flags ]
```

- `type`: 0 console, 1 screen, 2 chair, 3 desk, 4 bed, 5 locker, 6 crate,
  7 medical table, 8 equipment cabinet, 9 machinery, 10 imported Kenney
  `computer-system.glb` console, 11 structural beam, 12 structural rib,
  13 pipe run, 14 vent duct, 15 industrial light, 16 storage rack,
  17 hazard marker, 18 floor grate.
- `room`: room ID; `x,y,z`: local millimetres from room centre, `y` is base
  height; `rotation`: 0/90/180/270; `scale`: 50–200%; `material`: finish set
  0–5; `flags`: bit 0 no collision, bit 1 screen power.

The object block is separate from the approved architecture descriptor:
`header magic(4711) version(1) units(1000) count` plus 10 cells per record.
`arch/build-objects` emits it; the host validates and ingests it. Glon's
emitter batches ten records per recursion frame so the return stack stays
bounded at 84 objects. The block is 844 cells.

The catalogue has 19 definitions (18 procedural + one imported). The clean
rooms use the original ten procedural types plus the imported console; the
industrial cargo bay adds eight reusable detail types (11–18). See
`OBJECT-CATALOGUE.md` for dimensions, collision, parts and material roles.

| Type | Default W×D×H (m) | Collision half (m) | Parts |
|---|---|---|---:|
| 0 console | 1.30×0.75×1.30 | 0.70×0.44 | 22 |
| 1 screen | 1.20×0.10×0.72 | none | 8 |
| 2 chair | 0.62×0.62×1.05 | 0.33×0.33 | 13 |
| 3 desk | 1.80×0.80×0.76 | 0.92×0.42 | 18 |
| 4 bed | 1.05×2.10×0.75 | 0.55×1.08 | 13 |
| 5 locker | 0.80×0.55×1.95 | 0.42×0.30 | 9 |
| 6 crate | 0.90×0.70×0.75 | 0.47×0.37 | 10 |
| 7 medical table | 0.90×2.05×0.95 | 0.47×1.05 | 11 |
| 8 equipment cabinet | 1.10×0.55×1.80 | 0.57×0.30 | 9 |
| 9 machinery | 1.40×0.90×1.70 | 0.72×0.47 | 15 |
| 10 imported console | 1.30×1.00×0.87 | 0.65×0.50 | 1 mesh |
| 11 structural beam | 2.40×0.22×0.24 | 1.20×0.12 | 8 |
| 12 structural rib | 0.22×0.24×2.80 | 0.12×0.13 | 9 |
| 13 pipe run | 2.00×0.40×0.50 | 1.00×0.20 | 13 |
| 14 vent duct | 2.00×0.40×0.40 | 1.00×0.20 | 12 |
| 15 industrial light | 1.20×0.28×0.14 | 0.60×0.14 | 7 |
| 16 storage rack | 1.60×0.60×2.00 | 0.80×0.30 | 14 |
| 17 hazard marker | 1.20×0.40×0.02 | 0.60×0.20 | 5 |
| 18 floor grate | 1.20×0.80×0.03 | 0.60×0.40 | 11 |

`specs/spaceship.glon` places 84 instances: 35 in the six clean rooms and 49 in
the industrial cargo bay. `spaceship-alt.glon` keeps a 13-object clean layout;
`spaceship-mixed.glon` keeps an empty object list for the procedural annex.
Collision is a scaled/rotated 2D AABB from each definition; screens, lights,
pipes, ducts, beams and floor markers normally disable collision. Room centres,
portal centres and the walk route are clear.

## Industrial cargo bay

Room 5 is selected by **palette 3** and populated entirely from the Glon spec.
It is a contrasting industrial compartment, not a hardcoded C room:

- 8 structural ribs (170% scale), 4 overhead beams, 2 pipe runs, 2 vent ducts;
- 4 industrial lights, 2 storage racks, 7 hazard markers, 3 floor grates;
- 9 cargo-crate instances (scaled/stacked), 2 machinery units, 2 cabinets,
  1 locker, 1 console, 1 chair and 1 wall screen.

The bridge, medical bay, laboratory and crew quarters retain the approved clean
look. The storage and engineering rooms also remain clean; the cargo bay is the
single industrial compartment in this demonstration. The lab doorway now frames
the contrasting industrial bay beyond.

The industrial vocabulary is reusable in other industrial rooms. Hazard
markings are flat yellow/black geometry; recessed flanges, fasteners, grates,
hangers and brackets are geometry. No cargo-bay-specific construction
algorithm exists in C. See `INDUSTRIAL-CARGO-BAY.md` and
`INDUSTRIAL-MATERIALS.md`.

## Materials

`scenes/spacecraft.gcs` still defines exactly eight 256×256 display graphs:
`panel-offwhite`, `panel-lightgrey`, `panel-coolgrey`, `floor-nonslip`,
`ceiling-diffuser`, `trim-metal`, `door-armoured`, `vent-grille`. The last two
are reused verbatim from GCS-7. Graph definitions total 3,907 B; retained RGBA
textures remain **2,097,152 B**. No new industrial texture graph was generated
and the 2 MiB budget was not raised.

Palette 3 remaps the existing graphs: `door-armoured` for wall
backing/ceiling, `trim-metal` for wall panels/trim, `floor-nonslip` for floors
and `vent-grille` for vents. Clean palettes 0–2 are unchanged. The eight graphs
are shared across four palettes; no texture is duplicated.

A richer industrial palette would need additional graphs: two existing GCS-7
recipes (e.g. `floor-industrial`, `bulkhead-recessed`) add 524,288 B; three add
786,432 B, requiring a 10–11 graph / 2.5–3 MiB limit. That proposal is
documented but **not adopted**; it requires explicit approval. Hazard stripe,
bevel/inner-bevel/drop-shadow, mirrored-bitmask and emissive-texture operators
are not exposed by the current adapter; none was added. See
`INDUSTRIAL-MATERIALS.md`.

## Lighting and material separation

Texture graphs carry colour and micro-detail only; no ambient occlusion, lamp
glow or directional light is baked in. The host applies deterministic runtime
per-vertex ambient/point/bounce shading from ceiling fixtures plus unshaded
emissive diffuser strips, screens, indicators and industrial-light diffusers.
Changing lights does not require regenerating materials. Lighting probes are a
future research direction and were not implemented.

## Commands

Linux/WSLg (from this directory):

```sh
cd host
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials make
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --arch specs/spaceship.glon
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --arch-test specs/spaceship.glon
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --object-test specs/spaceship.glon
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --arch-bench specs/spaceship.glon 600 0
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --arch-shot specs/spaceship.glon evidence/industrial-cargo-bay
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --render-diagnostic specs/spaceship.glon evidence/industrial-cargo-bay
```

`--arch-shot` writes clean-room views plus the industrial cargo bay views
(`15`, `22`–`28`). Set `GCS11_OBJECTS=0` to render the surface baseline without
objects. `--grid-test`, `--grid-bench`, `--scene-test`, `--oktg-test`,
`--model-bench` and the older modes remain available.

## Windows demonstration

`host/build-windows.sh` cross-builds with Zig/raylib 5.5 and packages:

```text
experiments/glon-gcs11-materials/dist/windows/run-gcs11.bat
```

Run that launcher with no arguments. It starts
`glon-root/experiments/glon-gcs11-materials/specs/spaceship.glon` with the
eight-graph material scene, 84 objects, 19 types and the imported bridge
console. The packaged no-argument launcher was verified through Windows
interop; total startup was 459.954 ms. Walk from the bridge through the
laboratory corridor into the industrial cargo bay.

The packaged exe was also run for `--arch-test`, `--object-test`,
`--render-diagnostic`, `--arch-shot`, `--oktg-test`, `--grid-test` and
600-frame stationary/traversal/no-object benchmarks. The CC0 Kenney GLB and
colormap are present under
`glon-root/experiments/glon-gcs11-materials/assets/kenney-space-station/`.
Physical Windows playtesting of the industrial milestone is pending.

## Measurements

All 1280×720, 600 frames. Counts are box/geometry submissions and triangles,
not instrumented GPU draw calls. The imported console is one `DrawModelEx`
instance in the bridge; procedural objects submit parts individually.

Linux/WSLg:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Parts |
|---|---:|---:|---:|---:|---:|---:|
| Surfaces, no objects | 8.685 | 10.499 | 115.1 | 995 | 11,940 | 0 |
| All objects, stationary | 13.608 | 15.301 | 73.5 | 1,796 | 21,728 | 885 |
| All objects, traversal | 13.597 | 15.251 | 73.5 | 1,796 | 21,728 | 885 |

Windows interop:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Parts |
|---|---:|---:|---:|---:|---:|---:|
| Surfaces, no objects | 2.069 | 2.617 | 483.3 | 995 | 11,940 | 0 |
| All objects, stationary | 6.736 | 7.700 | 148.5 | 1,796 | 21,728 | 885 |
| All objects, traversal | 6.524 | 7.398 | 153.3 | 1,796 | 21,728 | 885 |

Construction/startup:

- Linux: object build 16.9–18.8 ms; material 66.7–78.0 ms; total startup
  538–559 ms; loader 46,595; heap 35,168; GC 2.
- Windows: object build 11.1–11.7 ms; material 63.7–66.7 ms; launcher total
  459.954 ms; loader 46,595; heap 35,168; GC 2; imported model load
  1.873–6.886 ms.
- No-object baseline: loader 46,579; heap 34,304; GC 1.

Memory and reuse:

- OpenKTG textures 2,097,152 B + imported Kenney texture 1,048,580 B = total
  3,145,732 B. The industrial milestone adds **0 B** of texture.
- Host arrays 4,168 B (object records 3,360 B; no-object 808 B).
- 84 instances from 19 definitions; cargo 49 instances from 15 types (7
  existing + 8 industrial). Eight graphs shared by four palettes, no duplicates.
- Eight new object definitions use 4,645 B of draw code and 288 B of
  `ObjectDef` entries; full host source diff is +165/−18 lines from `ad504bc`.
- Source sizes: `arch.glon` 11,699 B, `world.glon` 7,581 B,
  `specs/spaceship.glon` 4,992 B, material scene 5,499 B (3,907 B graph
  definitions).

The imported-model benchmark remains: Windows 1.025 ms vs 6.292 ms for 100
instances; Linux/WSLg 8.527 ms vs 13.955 ms. Potential future optimisation:
construct procedural meshes once/share them, or use GPU instancing; neither is
implemented because no defect required it and vocabulary composability was the
priority.

## Verification

- `ARCH_TEST` spaceship: 7 rooms, 6 connections, 7 components, 84 objects,
  hash `22c8ce3a250dc639`, object hash `d4df022f51f6e413`, repeat-identical,
  collision/navigation PASS, host 4,168 B.
- Alternate and mixed hashes remain `d7ee669ae9c59759` / `082fa02e0c2d1bb3`;
  alternate object hash `52a8e15fcab6a7eb`; mixed empty. Grid 100-room
  regression `WORLD_TEST ALL PASS` (100/180/100, reclamation, soak).
- `--object-test`: 84 objects, 19 types, 19 definitions, 3,360 B records; all
  malformed fields rejected; dry coplanar audit **0** box-face pairs for all 18
  procedural definitions (`box_faces_only=1`; curved-primitive AABB contacts
  ignored). No new coplanar geometry was introduced.
- `--render-diagnostic`: all object surfaces bound to OpenKTG textures; object
  UV repeat 0.45 m; near 0.05 / far 300; `GL_DEPTH_BITS=0` query quirk on
  WSLg/native AMD with GLFW's 24-bit default; palettes 0–3 print the expected
  material slots; `unique_oktg_graphs=8`.
- `--scene-test` and 8-graph `--oktg-test` PASS; graph hashes unchanged.
  Frozen S1 PASS at `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.
- Clean-room preservation: Linux shots are pixel-identical to the approved
  Phase B correction for every clean view except the laboratory doorway, which
  now reveals the industrial cargo bay. Windows crops are identical for
  medical/engineering/crew/screens/machinery/bed; bridge crops differ around
  the imported comparison console/chair while clean surfaces are unchanged.
  See the two `clean-preservation.txt` files.
- Packaged Windows launcher path is verified with no arguments; it loaded 84
  objects, 19 types and the imported model. Windows arch/object/diagnostic/
  shot/OKTG/grid/bench runs completed.
- Evidence: `evidence/industrial-cargo-bay/` (Linux shots, audit, diagnostics,
  logs, measurements) and `evidence/windows-industrial-cargo-bay/` (Windows
  shots, launcher, tests, logs). Historical Phase B correction evidence remains
  under `evidence/phase-b-correction/` and
  `evidence/windows-phase-b-correction/`.

## External 64 KB reference

`daivuk-64kb-shooter-techniques.md` records the external techniques, Glon
relationship, supported/partial/unimplemented status and future experiments. It
is reference material, not a Glon milestone. The industrial milestone applied
the reuse/compact-definition lessons through palette remapping, reusable object
definitions and flat hazard geometry. It did not implement texture instruction
evaluation, probes, animation, procedural audio or a new VM, and does not adopt
the 64 KB executable target.

## Limits and next milestone

- No new industrial OpenKTG recipe; the 2 MiB budget is exactly full. The
  industrial palette is a remap of existing graphs. A richer palette needs an
  approved 2.5–3 MiB / 10–11 graph experiment (proposal only).
- Hazard stripes, grates, bevel-like recesses and wear accents are geometry/flat
  colours rather than dedicated industrial textures.
- Uniform per-instance scale and 0/90/180/270 rotation only; 2D AABB collision;
  no per-part or vertical-stack collision.
- The imported console uses raylib's default unlit shader; no lighting bridge.
- No mesh caching/instancing or other premature renderer optimisation.
- No lighting probes, animation, procedural audio, Phase C automatic
  furnishing, enemies, combat or Android.
- Windows verification is automated/interop, not physical-playtest acceptance.
  The industrial bay is ready for manual visual assessment.

Phase C room furnishing recipes remain the next milestone and are not started.


## GCS-11 materials/lighting extension (current)

The approved extension reuses three display graphs from the GCS-7 library
verbatim: `bulkhead-recessed`, `floor-industrial` and `steel-brushed`. The
retained OpenKTG budget is now 11 graphs / 2,883,584 B (2.75 MiB); the imported
Kenney texture (1,048,580 B) remains separate. Auxiliary normal graphs are not
loaded.

Palette 3 now maps wall/panel/ceiling to `bulkhead-recessed`, floor to
`floor-industrial`, and door/trim to `steel-brushed`. The cargo bay uses four
Glon-placed type-15 fixtures as actual point lights, a 12×12 lighting floor
grid, 17 ray/AABB occluders, reduced ambient and a restrained specular term.
Clean rooms and corridors keep the accepted rendering path and appearance.

Four-state evidence is in `evidence/industrial-lighting/`:

- accepted baseline (copied cargo views),
- `materials-only/` (`GCS11_INDUSTRIAL_LIGHTING=0`),
- `lighting-only/` (`GCS11_INDUSTRIAL_MATERIALS=0`),
- `combined/` (defaults).

Windows evidence is in `evidence/windows-industrial-materials-lighting/`.
See `INDUSTRIAL-MATERIALS.md`, `LIGHTING-INVESTIGATION.md`,
`daivuk-64kb-shooter-techniques.md` and `INDUSTRIAL-CARGO-BAY.md`.

### Measurements (combined, 1280×720)

- 11 graphs, 2,883,584 B retained; material prepare 97.746 ms / generation
  97.100 ms (Linux `--oktg-test`).
- Linux 600 frames: 15.595 ms / 64.1 FPS stationary; 15.994 ms / 62.5 FPS
  traversal; 1,791 boxes, 21,944 triangles, 885 object parts.
- Windows 600 frames: 6.955 ms / 143.8 FPS stationary; 7.129 ms / 140.3 FPS
  traversal; same geometry counts.
- Windows packaged no-argument launcher: 84 objects, 19 types, 11 graphs,
  imported console, total 429.827 ms.
- Accepted baseline for comparison: 148.5/153.3 FPS; 21,728 triangles.

### Commands

```bash
cd host && make
./build/glon-gcs11 --arch-test specs/spaceship.glon
./build/glon-gcs11 --object-test specs/spaceship.glon
./build/glon-gcs11 --oktg-test scenes/spacecraft.gcs
./build/glon-gcs11 --grid-test 10 10 42
./build/glon-gcs11 --arch-bench specs/spaceship.glon 600 0
./build/glon-gcs11 --arch-bench specs/spaceship.glon 600 1
./build/glon-gcs11 --arch-shot specs/spaceship.glon evidence/industrial-lighting/combined
```

Windows launcher:
`experiments/glon-gcs11-materials/dist/windows/run-gcs11.bat`.

### Limitations

- True bevels/inner bevels, dedicated screw sockets and emissive texture regions
  remain unsupported by the current OpenKTG graph operations; see
  `INDUSTRIAL-MATERIALS.md`.
- The lighting is CPU per-vertex with ray/AABB occluders, not PBR, shadow maps,
  deferred rendering or a probe field.
- The generated-lighting research is a report only; no full probe system was
  implemented.
- Clean-room views are identical to the accepted evidence except regions where
  the changed cargo bay is visible through doorways/access openings, plus one
  low-intensity pixel in `00-bridge.png`.
