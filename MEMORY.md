## 2026-11-19 — GCS-11 industrial cargo bay and 64 KB techniques reference

- Commit `5b35b63` on `glon-gcs11-materials` (base `25b38e2`) adds the
  industrial cargo bay while preserving the approved clean bridge, medical,
  laboratory, storage, engineering and crew interiors. Phase C is not started.
- Cargo room uses palette 3, which remaps the existing eight OpenKTG graphs
  (`door-armoured`, `trim-metal`, `floor-nonslip`, `vent-grille`). No new
  material graph was generated; retained textures remain 2,097,152 B, imported
  Kenney texture 1,048,580 B, total 3,145,732 B. Hazard markings are flat
  yellow/black geometry.
- Added eight reusable procedural object types: structural beam, structural rib,
  pipe run, vent duct, industrial light, storage rack, hazard marker and floor
  grate. Glon places 49 cargo objects (15 types: 7 existing + 8 new); no C cargo
  algorithm. Existing crates are scaled/stacked. Full ship: 84 objects,
  19 types, 19 definitions, 3,360 B records, 844-cell object block.
- Object emitter now batches 10 records per recursion frame and bounds-checks
  `arch/emit-obj`; 84 objects no longer overrun the return stack. No memory-map
  change.
- Hashes: architecture `22c8ce3a250dc639`, object `d4df022f51f6e413`,
  repeat-identical; alternate/mixed hashes unchanged; grid 100-room ALL PASS;
  frozen S1 PASS. Dry coplanar audit reports 0 box-face pairs for all 18
  procedural definitions (`box_faces_only=1`; curved AABB contacts ignored).
- Windows 600-frame: no objects 2.069 ms/483.3 FPS; all objects stationary
  6.736 ms/148.5 FPS, traversal 6.524 ms/153.3 FPS; 1,796 boxes, 21,728
  triangles, 885 parts. Linux/WSLg: 8.685 ms/115.1 FPS baseline; 13.608/13.597
  ms, 73.5 FPS with objects. Counts are geometry submissions, not GPU draw calls.
- Windows packaged launcher verified no-argument: 84 objects, 19 types,
  imported bridge console, total 459.954 ms. Physical industrial playtest is
  pending and not claimed.
- Clean-room preservation: Linux clean shots pixel-identical to approved Phase B
  correction except the lab doorway, which reveals the industrial bay. Windows
  clean crops identical except bridge crops around the imported comparison
  console/chair; clean surfaces unchanged.
- External reference `daivuk-64kb-shooter-techniques.md` records the owner-
  supplied 64 KB talk techniques, Glon relationships and status. Glon did not
  adopt the 64 KB executable target; texture-instruction evaluation, probes,
  animation, procedural audio and a new VM are not implemented.
- Material-budget proposal only: 2–3 extra existing GCS-7 display graphs would
  add 524,288–786,432 B and require a 10–11 graph / 2.5–3 MiB limit; not adopted.
- Limits: no new industrial texture, no PBR/normal shader, no mesh caching/
  instancing, no probes/animation/audio, no Phase C, enemies, combat, Android,
  push, merge, tag or deployment.

## 2026-11-19 — GCS-11 Phase B rendering correction and imported model

- Commit `5adb72f` on `glon-gcs11-materials` (base `25b38e2`) corrects the
  Phase B object rendering after manual Windows playtest. No frozen S1,
  material recipe, GCS-7 or GCS-10 file changed; Phase C is not started.
- Diagnostics (`--render-diagnostic`, `--object-test`) confirmed texture
  binding was correct. The flat look came from object UVs using the 2.2–3.0 m
  surface repeat against low-contrast panel textures; object parts now use a
  0.45 m repeat and per-role tints. A tint path that briefly darkened world
  floors was caught and restricted to object parts.
- A dry coplanar-face audit found 23 pairs. Screen UI bars, screen mount, desk
  modesty, bed footboard, locker/cabinet plinths/tops/doors, crate rails,
  machinery housing/vents, console conduit and chair casters were fixed; the
  audit now reports 0 for types 0–8. The five type-9 hits are an AABB false
  positive on the tank/sphere cap.
- Projection changed from raylib near/far 0.01/1000 to 0.05/300; the depth-bit
  query returns 0 on both WSLg and native Windows/AMD (core-profile quirk);
  GLFW default is 24-bit. Console/desk/chair received additional real geometry.
- Added one CC0 Kenney Space Station `computer-system.glb` as object type 10
  (`5adb72f`; source commit `3694c687...`; 17,552 B; 306 vertices/176 tris;
  512×512 colormap). Glon still controls placement, rotation, scale, tint and
  collision. It is a comparison resource, not a model library.
- Windows `--model-bench 60`, 100 instances/frame: imported 1.025 ms vs
  procedural 6.292 ms; imported texture 1,048,580 B; OpenKTG textures remain
  2,097,152 B (total 3,145,732 B).
- Corrected Windows 600-frame: objects stationary 4.739 ms/211.0 FPS,
  traversal 4.749 ms/210.6 FPS; baseline 2.136 ms/468.1 FPS. 1,450 boxes,
  17,576 triangles, 496 parts. Linux/WSLg ranges: objects 14.190–17.993 ms/
  55.6–70.5 FPS stationary, 14.656–17.512 ms/57.1–68.2 FPS traversal.
- Phase A surface composition is preserved; only subpixel edge-AA differences
  from the near/far change (mean absolute channel difference ≤1.92). Packaged
  Windows launcher verified with the imported model loaded. Grid 100-room
  regression and frozen S1 pass.
- Limits: imported model uses raylib's unlit material shader; no lighting
  bridge, external model library, Phase C, enemies, combat, Android or further
  material refinement. Evidence in `experiments/glon-gcs11-materials/evidence/`.

## 2026-11-19 — GCS-11 Phase B reusable spatial objects

- Commit `5f14e52` on `glon-gcs11-materials` (base `25b38e2`, Phase A approved
  by Windows playtest; evidence finalized at `670c0e4`) adds a reusable object
  catalogue on the approved surface
  baseline. Phase C is not implemented. No frozen S1, parser, evaluator, GC,
  memory-map, GCS-7 or GCS-10 file changed.
- The architecture descriptor v1 is untouched. Glon emits a separate object
  block via `arch/build-objects`; `arch/objs` records are
  `type room x y z rotation scale material flags`. Glon places 43 objects
  across all seven rooms; the alternate spec uses 13. No room furnishing is
  hardcoded in C.
- Ten procedural definitions: console/display screen, chair, desk, bed, storage
  locker, cargo crate, medical table, equipment cabinet and machinery unit.
  They reuse shared part builders, the eight existing material graphs and flat
  pad/dark/emissive roles. No new texture and no imported mesh asset were
  added.
- Collision is a scaled/rotated 2D AABB from the definition; wall screens
  disable collision. Room centres and portal lines stay clear. Object block
  hashes `969002eb66d1a36b` (spaceship) and `52a8e15fcab6a7eb` (alt),
  repeat-identical; malformed object records rejected.
- Windows 600-frame with objects: stationary 3.676–4.811 ms/207.9–272.0 FPS,
  traversal 3.810–4.595 ms/217.6–262.4 FPS; 1,404 boxes/16,848 triangles/419
  parts. Baseline without objects: 2.713–4.204 ms/237.9–368.6 FPS (interop
  timing noise). Linux/WSLg: 15.551 ms/64.3 FPS vs 13.361 ms/74.8 FPS baseline.
  Object build 6.8–12.4 ms; ingest 0.001–0.002 ms; object records 1,720 B;
  host arrays 2,528 B.
- Phase A surfaces are preserved byte-for-byte with `GCS11_OBJECTS=0`. The
  packaged Windows launcher path was corrected to
  `glon-gcs11-materials` and verified by a no-argument start with 43 objects.
  Grid 100-room regression and frozen S1 pass.
- Limits: uniform scale, 0/90/180/270 rotation, 2D AABB collision, procedural
  parts only. No editor, Android, combat, further material refinement, push,
  merge, tag or deployment. Evidence in
  `experiments/glon-gcs11-materials/evidence/` and `dist/windows/`.

## 2026-11-19 — GCS-11 Phase A spacecraft surfaces

- Branch `glon-gcs11-materials` (base `25b38e2`, accepted GCS-10) adds
  `experiments/glon-gcs11-materials/`. Phase A only: clean spacecraft interior
  surfaces for the existing seven-room spaceship. No frozen S1, memory-map or
  GCS-7/GCS-9/GCS-10 file changed.
- New material scene `scenes/spacecraft.gcs`: 8 display graphs exactly at the
  2,097,152-byte retained limit. Six new OpenKTG compositions (off-white,
  light-grey, cool-grey panels, dark non-slip floor, ceiling diffuser,
  restrained trim) use only existing operators; `vent-grille` and
  `door-armoured` are reused verbatim from GCS-7 with hashes `a9d4f75e` and
  `3c6247ca`. Catalogue/previews in `materials/`.
- Geometry adds recessed panel seams, removable access panels with fasteners,
  floor/ceiling/portal trim, occasional vents, full-height portals with headers
  and frames, and panelled corridors. Runtime vertex lighting and unshaded
  emissive ceiling strips are separate from the texture graphs; no illumination
  is baked into materials.
- Deterministic: spaceship hash `db807714427f60a9`; alt `d7ee669ae9c59759`;
  mixed `082fa02e0c2d1bb3`; grid 100-room regression 100/180/100 PASS. Frozen S1
  PASS. Material determinism and 8-graph budget PASS.
- Windows interop 600-frame: stationary 2.241 ms/446.1 FPS, traversal
  2.081 ms/480.5 FPS; 1,002 boxes/12,024 triangles. Linux/WSLg: ~9.13 ms/
  109.5 FPS stationary. Startup 320–556 ms; textures 2,097,152 B; loader
  44,787; heap 34,208; GC 1.
- Phase B object vocabulary and Phase C room recipes are not implemented. No
  editor, Android, combat, push, merge, tag or deployment. Windows demo:
  `dist/windows/run-gcs11.bat`; evidence in `evidence/`.

## 2026-11-19 — GCS-10 user-defined architecture

- Commit `4d7fb5b` on `glon-gcs10-architecture` (base `d168312`) adds loadable
  Glon architectural vocabulary and a seven-room irregular spaceship section.
  The GCS-9 host gains `--arch`/`--arch-test`/`--arch-bench`; no C layout is
  hardcoded.
- Explicit room names/purposes, dimensions, positions, connections, spawn,
  palette and component placements are edited in `.glon` spec files without a
  C rebuild. The same grid recipe remains functional.
- Spaceship: 7 rooms/6 connections/7 components, deterministic hash
  `db807714427f60a9`; alternate spec hash `d7ee669ae9c59759`; mixed explicit +
  2×2 procedural annex: 11/11/11, hash `082fa02e0c2d1bb3`; collision/navigation
  pass. Grid 100-room regression still passes.
- Windows 600-frame spaceship: stationary 0.799 ms/1252 FPS; traversal
  0.844 ms/1184.6 FPS; 78 boxes/936 triangles. Startup 321.569 ms; host 800 B;
  loader 44,787; heap 34,208. Materials reuse the eight GCS-7 recipes; no new
  textures.
- Descriptor v1 limitation: no room-name/purpose table; names/purposes stay in
  Glon authoring data and are not displayed by the host. Rooms are axis-aligned
  rectangles with parallel facing-wall connections; no rotated/multi-floor/
  arbitrary-portal architecture. Components are not dynamically scaled.
- GCS-7/GCS-9 baselines, frozen S1 and material hashes remain unchanged. No
  push, merge, tag or deployment.

## 2026-11-19 — GCS-9 Phase B generic descriptor host

- Commit `d055e24` on `glon-gcs9-procedural` adds a raylib host that loads the
  Phase A Glon world vocabulary, runs `world/build-grid`, and ingests the
  generic descriptor into dynamically allocated room/connection/component
  arrays. The host has no C grid construction algorithm.
- 1/10/100 rooms ingest and render; collision and portal traversal pass; a
  stepped route from spawn reaches the furthest room. Six malformed descriptor
  mutations are rejected. Descriptor storage is reclaimed after host copy and
  ten repeated constructions do not grow host/managed storage.
- Windows 600-frame measurements at 1280×720: 100 rooms stationary 2.849 ms
  avg / 351.0 FPS; traversal 3.196 ms / 312.9 FPS; 1,680 box submissions and
  20,160 triangles per frame. Total 100-room startup 482.115 ms; host arrays
  15,104 B; retained textures 2,097,152 B; loader 42,518; heap 36,304; GC 1.
  Linux/WSLg 120-frame cross-check: 90.6 FPS stationary, 88.0 traversal.
- A self-contained Windows demo is at `dist/windows/run-gcs9.bat`; the exe ran
  through Windows interop for tests and benchmarks. No physical playtest,
  culling, renderer optimisation or dynamic component scaling is claimed.
- GCS-7 material hashes/scenes and frozen S1 remain unchanged. No push, merge,
  tag or deployment.

## 2026-11-19 — GCS-9 Phase A Glon world generator

- Commit `ecd4c06` on `glon-gcs9-procedural` (base `4f656ed`) adds a loadable
  Glon construction vocabulary and a generic flat world descriptor. The single
  command `world/build-grid rows cols seed` constructs 1, 10 or 100 rooms at
  runtime; the host contains no world-construction algorithm.
- The 100-room 10×10 case emits 100 room records, 180 open-portal connections,
  100 light placement records and a 2,871-cell descriptor. Same-seed hashes are
  stable; seed variation changes the descriptor. Reachability, IDs and
  references pass.
- Measured: `world.glon` 7,581 B; loader 41,228→42,482 after loading (42,598
  after the largest command block); 100-room heap high 37,312 cells; 100-room
  construction 120.219 ms in the evidence run (median 124.677 ms across three
  repeats); 2 GCs. Explicit collection after a simulated host copy reclaimed
  3,904 cells.
- The first per-room recursive generator exhausted the return stack at 100
  rooms. The verified generator batches ten rooms per frame and iterates
  connections by row/column. No frozen S1, parser, evaluator, GC or memory-map
  change was made.
- GCS-7 material hashes/scenes still pass and frozen S1 is unchanged. No host
  ingestion, renderer optimisation, dynamic component scaling or Android work
  was added. No push/merge/tag/release.

## 2026-11-18 — GCS-7 acquired material library

- Commit `e816d1a` on `glon-gcs7-material-library` adds eight provenance-backed
  OpenKTG recipes, catalogue metadata, acquisition/translation tools and four
  scenes; GCS-6 engine/frozen S1 hashes remain unchanged.
- Acquired sources: CC0 Freeman `.ptex`, MIT Material Maker examples, MIT
  Tuxalin shader math, public-domain Farbrausch references. W3 `.k` extraction
  remains blocked by missing runtime; no bitmap runtime dependencies.
- Recipes are 7–11 nodes/1.5–2.3 KB each; scenes use 8 graphs and 2 MiB retained,
  peak ≤2.1 MiB. Deterministic hashes and save/reload pass; GCS-6 regression and
  frozen S1 pass.
- Visual quality is materially richer for steel/rust/grille, but panel/paint
  translations remain approximate due missing step/bevel/rich-color operators.
  Rejected non-target sources and an independent catalogue-authoring scene are
  recorded. No engine changes, no push/merge/tag.

## 2026-11-18 — GCS-6 bounded OpenKTG integration

- Commit `e4041ce` on `glon-gcs6-openktg` vendors public-domain OpenKTG at
  `8c8f82c2ae01133370e649bbc05916e7aceecadd` and exposes it through a thin C
  adapter, selected by `type=openktg graph=...`; GCS-4/GCS-5 paths remain.
- Noise, cells, transforms/tiling, Paste blending, distortion, blur, normals,
  bump lighting, colourisation and GlowRect panels are used; external glyph
  masks reuse GCS-5 `g`/`R`. Budgets: 256², 8 graphs, 32 nodes, 8 MiB live,
  2 MiB retained; main scene peak 2.1 MiB and final 1.57 MiB.
- Post-freeze acceptance hash `16779fc2` (normal `d1d587ef`); tests, save/reload,
  1,000 updates, loader 43,316 and frozen S1 pass. ASAN/UBSAN clean.
- No-code-freeze hashes recorded; Windows not built. Actual normal-mapped shader
  is not implemented; baked Bump is shown. OpenViking and architecture memory
  record the detailed findings. No push/merge/tag.

## 2026-11-18 — GCS-5 composable texture graphs

- Commit `b934952` adds a bounded host-side texture DAG with nine operations
  (solid/noise/gradient/glyph/transform/tile/blend/colourise/emboss), graph
  caching, embedded 8×8 glyphs and scene graph materials with repeat-aware UVs.
- GCS-5 graph room hashes are deterministic (`414a5e18`, `f1264c25`,
  `86d9fec5`); fixed GCS-4 material hashes remain unchanged. Duplicate graphs
  share cache slots; full test suite passes, loader remains 43,316 and frozen S1
  is unchanged.
- Post-freeze `scene-graph-accept.gcs` uses a transformed glyph, independent
  noise branch, shared tiled intermediate, colour mapping and emboss; graph hash
  `f0757881`, tests passed and frozen hashes remained identical.
- Steady-state draw is unchanged; graph generation is startup-only. Observable
  tiling/aliasing, stretched UVs and flat lighting remain. No Windows build;
  no push/merge/tag.

## 2026-11-18 — GCS-4 procedural materials

- Commit `df7f762839e9048491010f4b06e1e53845c1dd42` adds three deterministic
  host-generated material families (brushed metal, floor plate, control panel)
  to GCS-2/GCS-3 scenes.
- 256×256 RGBA textures are generated once at scene load, cached, uploaded after
  the raylib context, and cleaned up on reload/close. No Glon/collision changes.
- Material tests pass deterministic hashes, duplicate-recipe cache hit,
  different-seed variation, invalid/duplicate/out-of-range/unsupported rejection,
  1,000 updates, loader 43,316 and frozen S1.
- Post-freeze warm-lab scene with new recipes loaded unchanged; hashes stable.
- GCS-4 medical frame median 13.641 ms vs GCS-3 flat 12.929 ms; no improvement
  claimed. Windows raylib dependencies unavailable. No push/merge/tag.
## 2026-11-18 — GCS-3 multi-room spatial composition

- Commit `2cd372771774716977c482a4c73b628ac8d407d3` on
  `glon-gcs3-multiroom` adds a bounded room/connection graph and derives room
  walls, openings, corridors, collision and door planes from scene data.
- Legacy GCS-2 scenes remain loadable through the original parser. Multi-room
  format uses world-centre rooms, room-local placements, facing-wall
  connections and one door per connection.
- Two-room medical/control demo and three-room layouts pass door passage,
  independent switch/light links, save/reload, invalid graph validation and
  1,000 updates with loader 43,316 and no HALT.
- Post-freeze no-code three-room L layout loaded unchanged; executable/Glon/host
  hashes identical. No performance improvement claimed.
- Windows raylib toolchain unavailable; no Windows build. No push/merge/tag.
## 2026-11-18 — GCS-2 data-driven scene assembly

- Commit `268df19b77f41a4df261be56dbfd82292df4cde2` on
  `glon-gcs2-scene-assembly` makes room geometry/placements data-driven and
  runs medical bay, control room and third scene via one executable and one
  Glon component source.
- Initial capability: room/corridor/door/switch/light/bed geometry was hardcoded
  in C; GCS-1 could configure components/links but not a second room.
- `scene.gcs` adds scene/room/spawn/corridor/component/place/prop/link records
  with strict validation, fixed capacity 7/2/2/6, save/reload, and `GCS_CONFIG`
  startup selection.
- Third scene was written after freezing executable/source; tests pass and all
  hashes remained unchanged (no-code acceptance).
- Tests: medical/control/third, independent links, door behavior, save/reload,
  invalid/duplicate/out-of-range/malformed configs, 1,000 updates, loader
  43,316, no HALT. Performance within host noise; no improvement claimed.
- No push/merge/tag/release.
## 2026-11-18 — GCS-1 component composition

- Commit `f8dbeef3cc25612a7ba2b6f39fd2659b0b6b00fa` on
  `glon-gcs1-composition` demonstrates seven doors, two switches and two lights
  in one raylib medical bay.
- Glon owns door, switch, light and the data link `switch 0 -> light 0`; switch 1
  and light 1 are unlinked. Host supplies input/spatial/camera/render only.
- `scene.gcs` records components and connections; save/reload into a fresh
  session preserves IDs, associations and initial state.
- Tests pass: door behavior, switch/light composition, independence, invalid
  IDs/masks, multi-event ordering, malformed config rejection, 1,000 updates,
  loader stable at 43,252, no HALT.
- Performance is within host noise versus ABI `4f85a05`; no speed claim. Loader
  +544 cells. No push/merge/tag/release.
## 2026-11-18 — raylib host POC and component ABI

- POC `75ffd6fcd19314b9c7bf32b68ca6e4971028e064` demonstrated one
  Glon-controlled automatic door in a raylib 5.5 3D medical bay.
- Component ABI `4f85a0543166bc840f46d268020c3cb319b0b78e` replaced 28 input
  blocks and stdout state capture with edge-triggered G1A live events and
  `r0_s1_result` reads from a pre-parsed `values` block.
- Seven independent instances, deterministic event ordering, native collision/
  distance and 1,000-update loader stability (42,708 cells, no HALT) passed.
- Five alternating runs: frame differences are within host-load noise; the ABI
  is not demonstrably faster (Glon 0.235 ms one / 1.310 ms seven vs POC 0.193 /
  1.127 ms). Loader +273 cells.
- Branch `glon-raylib-host-poc`; archived AVP `ee106b7` untouched. No push,
  merge, tag, release or deploy.
## 2026-11-18 — G6N.3 stopped; library-backed host decision

- Stopped bespoke 3D-engine development. Glon will use established rendering,
  collision, audio and asset-loading libraries through a small host interface.
- Current stable checkpoint is G6N.2: global union door broadphase, exact
  deterministic probe equivalence, 90.73 ms/11.0 FPS vs 104.92 ms/9.5 FPS off,
  G6M-equivalent 59.14 ms/16.9 FPS. Exact per-door narrowphase remains the
  bottleneck in the central corridor.
- G6N.3 layout and per-door AABB work are not implemented. Requirements are
  preserved in `G6N3-EXPANDED-SHIP-DESIGN.md`; checkpoint in `G6N3-STATUS.md`.
- Per-door/group prototypes inside recursive Glon door checks hit loader/VM
  limits and were not retained; future host/library collision should own them.
- No push/merge/tag/release; changes remain uncommitted.
## 2026-11-18 — G6N.2 door collision/LOS broadphase

- Added and enabled a conservative static union AABB for the seven door portals
  before the exact leaf narrowphase. Broadphase on/off produces identical
  deterministic G6N door probe results.
- GL 180-frame bench: 104.92 ms → 90.73 ms (9.5 → 11.0 FPS), but still short of
  G6M-equivalent 59.14 ms/16.9 FPS. Headless corridor walk is unchanged because
  it lies inside the union.
- Remaining bottleneck: per-door leaf narrowphase in the central corridor.
  Per-door/group index is the next step and was not implemented.
- Full `make test` and frozen S1 passed. Windows G6N.2: 8,309,248 bytes,
  SHA-256 `e81ed0a7...`.
# GLON / S1 — Project Memory

Canonical transfer-memory document. Compact orientation for a new session; the
detailed documents remain authoritative for their own subjects and are linked
at the bottom. Do not treat this file as a substitute for the source or the
detailed reports.

## 1. What this project is

GLON is a tiny embeddable REBOL-family runtime built as an experiment in how
much high-level language machinery can be constructed above a very small,
stable execution substrate, rather than by continually enlarging the machine.

```text
hardware / WASM / host
        ↓
frozen S1 machine
        ↓
R0 evaluator + RAW trapdoor
        ↓
GLON
        ↓
libraries / applications / dialects
```

Central principle: **Forth optimises transparency of execution; Glon optimises
transparency of intention.** RAW remains the generic low-level trapdoor; the
shorthand is "stay in GLON unless you genuinely need to descend".

Design decision: **Glon abstractions are permeable.** High-level language and
GUI dialects must retain a defined trap door to the underlying host substrate
(raw HTML/CSS/DOM/browser APIs, and the RAW/S1/HOST runtime substrate). This is
formalised as the **Substrate Principle** in `DESIGN.md`.

## 2. Frozen invariants

- **S1 has exactly seven irreducible primitives** and no eighth:
  `LIT DUP DROP @ ! 0BRANCH HOST`. IP/SP/RP/HP are memory-mapped; calls,
  returns, jumps, loops and non-local control are all derived.
- **S1 is frozen** at tag `s1-frozen-v1` (`f90496c…`); `./check-frozen-s1.sh`
  must keep passing. There is a WASM target (`glon-w2-standalone-v1`).
- **HOST is mundane**: arithmetic, comparison, allocation, I/O, diagnostics.
  It must never acquire evaluator or control semantics.
- **RAW** is the generic first-class low-level trapdoor, with a symbolic ABI;
  the loader/preprocessor is legitimate tooling (there is no pretence of "no
  preprocessing").

## 3. Already demonstrated (not future work)

Above the frozen substrate, without adding an S1 primitive, the project has
already built and tested:

- a genuine R0 evaluator running as S1 machine code;
- words, blocks, contexts, functions and lexical closures;
- lexical capture and captured mutation;
- recursion;
- zero/one/multiple result arity;
- definitional non-local `RETURN` through unaware callers;
- user-defined first-class escape;
- first-class `RAW` with a symbolic ABI;
- a user-space cooperative debugger (suspend/inspect/resume);
- cooperative green threads with suspend/resume and task-local execution state;
- a shared-heap exact, non-moving, cycle-safe mark/sweep GC;
- user-defined structured datatypes (`datatype!`, `person!`, `graph-node!`, …);
- a managed immutable `STRING!`;
- a managed runtime `BLOCK!`;
- task return-stack overflow protection;
- a standalone WebAssembly build with a tiny handwritten JS host.

## 4. Current benchmark baseline (P5)

P5 (`fib-opt-p5`) is the current optimisation baseline. Naive recursive
Fibonacci (`fib: func [n] [ either <= n 1 [ n ] [ + fib - n 1 fib - n 2 ] ]`):

| metric | P3 | P4 | P5 |
|---|---|---|---|
| fib 25 result / calls | 75025 / 242785 | 75025 / 242785 | 75025 / 242785 |
| logical lookups | 1 699 493 | 1 092 531 | 1 092 531 |
| direct lexical-slot accesses | — | 606 962 | 606 962 |
| slots examined (linear) | 11 653 672 | 11 046 710 | **0** |
| hash probes | — | — | 2 185 061 |
| parent hops | 1 092 530 | 1 092 530 | 1 092 530 |
| managed allocs / GC cycles | 1 / 0 | 1 / 0 | 1 / 0 |
| fib 25 wall-clock (median) | ~10.2 s | ~10.0 s | ~8.0 s |
| fib 20 wall-clock (median) | ~0.91 s | ~0.82 s | ~0.71 s |

P4 removed static lexical scanning (`T_BOUND` depth/slot). P5 removed dynamic
name scanning: profiling showed every remaining `fib 25` dynamic lookup was a
global (`either`, `<=`, `+`, `-`, `fib`), and the ~11M slot examinations were
entirely linear scans of the global context plus the child-context miss. Each
context now carries a fixed hash index over the interned word id (word id →
slot; open addressing, linear probing, no tombstones); `r_lookup` probes it when
`count < cap` and falls back to the ordered scan when the index is full. The
ordered `(word,value)` pairs remain authoritative for storage, rebinding,
introspection, the debugger and RAW; the hash is only an index. Dynamic
rebinding, closures, promotion, multitasking, RAW and the debugger are all
unchanged. 326 regressions pass and the frozen-S1 guard passes; P5 is retained.
Name resolution is no longer the dominant cost — the leading candidates are now
evaluator dispatch, argument/subexpression evaluation and native/HOST
arithmetic.

### Rebol3 comparison (measured, same PC)

On the same PC, using the same naïve recursive Fibonacci workload, local
**Rebol3** (Oldes' `Rebol/Bulk 3.22.1`, Windows-native) measured `fib 20`
~0.0089 s and `fib 25` ~0.099 s, while **Glon P5** measured ~0.806 s and ~9.01 s
— about **~90× faster** on fib 20/25. This is one workload/one PC/one timing
method, not a general claim. Full method and caveats (cross-environment
Windows-vs-WSL2, ms timer resolution): `R3-FIB-COMPARISON.md`.

### P6 diagnostic conclusion (where the ~9 s goes)

P6 (`fib-profile-p6`) counted the interpreter's work for `fib 25`: **1.1 billion
S1 opcode dispatches** — ~4560 per fib call, and **169 million HOST calls**
(~698 per call, ~279× the fib's own 606 961 arithmetic natives). The opcode mix
is dominated by the memory-mapped register-access idiom: LIT 43.8%, `@` 19.3%,
`!` 12.8% (76% total), HOST 15.3%, `0BRANCH` 4.6%. At the `-O0` baseline that is
~8.8 s ≈ ~24 CPU cycles per opcode.

Conclusion: the cost is **instruction amplification** (the Glon evaluator
expressed in S1 expands each fib call into thousands of LIT/`@`/`!`/HOST cells,
because IP/SP/RP/HP are memory-mapped), compounded by an **unoptimised `switch`
dispatch** (`-O0`). Hash lookup is now immaterial (0.2% of opcodes). Leading P7
candidates, in order: (1) reduce emitted S1 instruction count; (2) cheaper
dispatch (`-O2` / computed goto) — a separate experiment. Full detail:
`FIB-OPT-P6-PROFILE.md`.

### P6B compiler control (how much is the unoptimised C build?)

P6B (`fib-profile-p6b-compiler`) changed only the C optimisation level, not the
S1/Glon source. `fib 25` (1.1071B opcodes fixed): `-O0` 8.54 s → `-O1` 4.99 s
(1.71×) → `-O2` 4.00 s (2.13×) → `-O3` 4.05 s (2.11×, tied with `-O2`). The
opcode switch was already a jump table even at `-O0`; the `-O2` win is register
promotion + HOST inlining, not a dispatch change. Normal compilation removes
~half the time, cutting the R3 gap from ~86× to ~40× — a modest speedup
(Outcome B). Instruction amplification remains dominant; P7 stays justified,
now measured from a ~4.0 s `-O2` baseline. Full detail:
`FIB-OPT-P6B-COMPILER.md`.

### P7 evaluator density (say the same thing in fewer S1 words)

P7 (`fib-opt-p7-density`) is the first emitted-evaluator-code density pass: no
S1 change, no opcode change, no HOST semantics. It found the hot path dominated
by call/return overhead + `reduce` round-trips (the `subexpr` value-dispatch
tail, `reduce` after every argument) and removed them: tail-call elimination
(`CALL X; EXIT` → `BRANCH X`), a dense `reduce` with an `N == 1` fast path,
`discard` inlined into `block_eval`, and `BOUND`/arithmetic-native dispatch
reorders. Result: `fib 25` S1 instructions **1,107,100,190 → 1,023,582,152
(−7.54%)**; amplification 4560 → 4216 ops/call, 414.6 → 383.3 ops/subexpr,
698 → 656 HOST/call; every evaluator event counter unchanged (same work, denser).
Wall-clock `-O2` ≈ 4.9 s → 3.6 s (~1.37×), cutting the R3 gap to ~36×. 326/326
tests pass; frozen-S1 guard passes. Next target is the activation/binding path
(`invoke_closure` + `mkctx` + `append` ≈ 28%). Full detail:
`FIB-OPT-P7-DENSITY.md`, `FIB-OPT-P7-RESULTS.md`.

### P8 lazy context hash (activations don't need a full hash index)

P8 (`fib-opt-p8-lazy-ctx`) targets the activation path. It found that every one
of fib's 242,785 arity-1 activations eagerly zeroed a 16-slot P5 hash index and
`hash_insert`ed its parameter, yet the child-context hash was **never hit** —
all ~1.09M probes were misses for global words, and parameters resolve via P4
`T_BOUND`/`load_lex`. P8 makes the hash threshold-lazy (`HASH_MIN = 4`): `mkctx`
no longer zeroes it, `append`/`set` materialise it (via a new `build_hash`) only
when count reaches `HASH_MIN`, and `lookup` uses the linear scan below that.
Result: `fib 25` **1,023,582,152 → 925,982,568 (−9.5%)**; amplification
4216 → 3814 ops/call, 383.3 → 346.7 ops/subexpr, 656 → 588.5 HOST/call;
hash-probes halved (2.19M → 1.09M, all global hits). Wall-clock `-O2` ≈ 3.7 s
→ 3.2 s (~1.16×), R3 gap ~32×. 326/326 tests pass; frozen-S1 guard passes.
Remaining activation cost is the 9-field frame save/restore + parameter `append`.
Full detail: `FIB-OPT-P8-LAZY-HASH.md`, `FIB-OPT-P8-RESULTS.md`.

### P9 dense frame (allocate once, store at fixed offsets)

P9 (`fib-opt-p9-frames`) tested whether the activation frame could be densified
by reserving the frame base once and storing the 9 fields at fixed symbolic
`FRAME_*` offsets instead of nine derived `>R` pushes (each re-reads/rewrites the
memory-mapped RP). Result: **essentially a negative result** — `fib 25`
instructions fell only **−0.94%** (925,982,568 → 917,242,308; 3814 → 3778
ops/call), and wall-clock is a wash (~3.2 s), because the `>R` RP traffic is
cheap LIT/`@`/`!` while the fixed-offset stores add `HOST ADD` address
arithmetic. Layout, RAW ABI, alignment and semantics are unchanged; 326/326
tests pass; frozen-S1 guard passes. P9 is retained (small, correct) but the
finding is that **no further interpreter-density pass is likely to change the
performance class** — the remaining ~917M ops are fundamental interpretation
overhead (tagged dispatch, memory-mapped registers, call convention). Next
experiment should **compile the frozen S1 stream** instead of interpreting it.
Full detail: `FIB-OPT-P9-FRAMES.md`, `FIB-OPT-P9-RESULTS.md`.

### P10A compiled-S1 baseline (what does interpretation itself cost?)

P10A (`fib-opt-p10a-compiled-s1`) answered the controlled question by
mechanically compiling the frozen S1 stream: a driver emits a literal
computed-goto C transcription of `M[256..asm_here())` (one label per
instruction, operands as constants, a verbatim copy of the frozen `host()`
switch, `goto *table[IP-256]` dispatch), compiles it `-O2 -shared -fPIC`, and
runs it through a new `r0_s1_run_compiled` (same setup, different executor).
`IP/SP/RP/HP` stay memory-mapped; HOST unchanged. **Result: the interpreted
layer (opcode fetch + decode + switch dispatch) costs ~2.4×.** `fib 25` fell
from ~4.3 s (interpreted, same session) to ~1.8 s; compiled is ~18× slower than
R3 (was ~32×). Correctness: fib/tree/raw all MATCH; 326/326 interpreted tests
pass; frozen-S1 guard passes. The remaining ~18× is the memory-mapped-register
access + HOST dispatch + the ~3.8k-op/activation S1 stream itself — the P10B
targets. Next experiment: **P10B register promotion / HOST intrinsic expansion**.
Full detail: `FIB-OPT-P10A-COMPILED-S1.md`, `FIB-OPT-P10A-RESULTS.md`.

### P10B register promotion (what does memory-mapped register traffic cost?)

P10B (`fib-opt-p10b-registers`) held `IP`/`SP`/`RP` in C locals during
compiled-S1 execution (HP stays memory-mapped), lowering the frozen `LIT 0/1/2
@`/`!` idiom to direct local access and passing `sp` by value through HOST, with
explicit synchronisation only at entry/`HALT`/`HOST_DUMP`. **Result: ~5× faster
than P10A.** `fib 25` ≈ 0.43 s (was ~2.0 s P10A, ~4.3 s interpreted); the R3 gap
falls to **~4.3×**. Static register-cell accesses drop from ~17,000 to ~160.
HOST calls are unchanged (142.9M) and now dominate. Correctness: 5 workloads
(fib/tree/raw/non-local-return/closure) MATCH; 326/326 interpreted tests pass;
frozen-S1 guard passes. Next target: **P10C HOST intrinsic expansion**.
Full detail: `FIB-OPT-P10B-REGISTERS.md`, `FIB-OPT-P10B-RESULTS.md`.

### P10C HOST intrinsic expansion (is HOST dispatch the remaining cost?)

P10C (`fib-opt-p10c-host`) lowered the 12 pure arithmetic/comparison HOST
operations inline into the compiled-S1 path (the S1 stream still says `HOST`;
`ALLOC`/`PUTCHAR`/`PRINT`/`DUMP` stay generic). Result: **no speedup (~1.0×)** —
`fib 25` ≈ 0.38 s (P10B ≈ 0.38 s), ~3.8× R3. The generic HOST dispatcher was not
the bottleneck: the remaining cost is the data/return-stack cell memory traffic
(`M[sp]`/`M[rp]`) and the per-instruction computed-goto, not the HOST switch.
Correctness: 7 workloads (incl. arithmetic edge cases) MATCH; 326/326 tests
pass; frozen-S1 guard passes. Next target: **P10D data/return-stack cell traffic
or computed-goto elimination**.
Full detail: `FIB-OPT-P10C-HOST.md`, `FIB-OPT-P10C-RESULTS.md`.

### P10D single TOS cache (is the top stack cell traffic the cost?)

P10D (`fib-opt-p10d-tos`) cached the top data-stack element in a C local `tos`
(`sp` shifts to point at the second-from-top; flush `M[--sp]=tos`, reload
`tos=M[sp++]`; the SP register idiom is virtualised). Result: **modest positive
~1.32×** over P10C — `fib 25` ≈ 0.31 s, ≈ **3.1× R3**; ~28% fewer `M[sp]`
references. The remaining cost is the second-from-top cell, the return stack,
and the per-instruction computed-goto (~917M indirect jumps). Correctness: 8
workloads MATCH; 326/326 tests pass; frozen-S1 guard passes. Next candidates:
**P10E two-cell TOS/NOS caching** and/or **computed-goto elimination**.
Full detail: `FIB-OPT-P10D-TOS.md`, `FIB-OPT-P10D-RESULTS.md`.

### P10E two-cell (TOS + NOS) caching

P10E (`fib-opt-p10e-nos`) cached the second stack item (`nos`) too, with `sp`
pointing at the third (`sp-2` = top slot). Result: **small gain ~1.08×** over
P10D — `fib 25` ≈ 0.29 s, ≈ **2.9× R3**. Memory-reference count is unchanged;
the win is latency hiding (the refill `nos=M[sp++]` is off the arithmetic's
critical path). Deeper stack caching is not worth pursuing. The remaining ~2.9×
is dominated by the per-instruction **computed-goto dispatch** (~917M indirect
jumps). Correctness: 8 workloads MATCH; 326/326 tests pass; frozen-S1 guard
passes. Next experiment: **computed-goto dispatch elimination** (direct
fall-through for sequential S1).
Full detail: `FIB-OPT-P10E-NOS.md`, `FIB-OPT-P10E-RESULTS.md`.

### P10F sequential fall-through / dispatch elimination

P10F (`fib-opt-p10f-fallthrough`) removed the per-instruction `goto *T[ip-256]`
for sequential S1 flow (fall-through in generated C; only `0BRANCH`, the
`LIT 0 !` branch idiom, `HALT` and error paths dispatch). Result: **near-negative
~1.05×** over P10E — `fib 25` ≈ 0.29 s, ≈ **2.9× R3**. Static dispatch sites
collapse 4,519 → 354 (~92%), but the CPU branch predictor was already absorbing
the indirect jumps for sequential flow, so runtime barely moves. The remaining
~2.9× is the work inside the operations and the remaining `M[sp]`/`M[rp]`
memory traffic — no single dominant lever remains. Correctness: 8 workloads
MATCH; 326/326 tests pass; frozen-S1 guard passes. Next: measured re-profiling
rather than another micro-optimisation.
Full detail: `FIB-OPT-P10F-FALLTHROUGH.md`, `FIB-OPT-P10F-RESULTS.md`.

### Closure-origin binding law + CASE (post-Alpha)

A review for "can CASE be ordinary Glon?" found CASE-as-Glon impossible on the
old runtime: turning a caller's block into a closure hit five general bugs
(shadowed params parsed as outer `T_BOUND`; literal func re-evaluated under
its own live activation mis-captured; closures in escaped closures and
dead-origin blocks read stale slots; factory promotion gave a snapshot copy and
clobbered the factory's `RV_CTX`; a fresh closure was swept by a GC triggered
by its own promotion). Fixed in the func/mkclosure/parser path only (fib hot
path untouched, +224 code cells); the law is in `GLON-ALPHA-LAWS.md` §4.
`case` is now pure Glon in `demo/shop/case.glon` (block conditions; RETURN in
an action returns from the action). It is not in `common.glon`: the shipped
bundles have no headroom (traffic.html is 506/511 forms per block; the G1E
image fills the loader heap). Tests: `r0_s1_case_tests.c`.

## 5. Milestones (branch / tag → commit)

In order:

| milestone | tag | commit |
|---|---|---|
| S1 substrate | `s1-frozen-v1` | `f90496c` |
| R0 evaluator + trapdoor | `r0-trapdoor-v2` | `9ce3d82` |
| debugger | `debugger-d1-frozen-v1` | `6d6c50c` |
| standalone WASM | `glon-w2-standalone-v1` | `0329df2` |
| M1 multitasking | `glon-m1-multitasking-v1` | `7e81134` |
| M2 GC | `glon-m2-gc-v1` | `f58870b` |
| M3A datatypes | `glon-m3a-datatypes-v1` | `48c7d81` |
| M3B genealogy | `glon-m3b-genealogy-v1` | `a04822f` |
| M3C STRING! | `glon-m3c-string-v1` | `393c0e2` |
| M3D BLOCK! | *(untagged)* | `f221b84` |
| P1 profiling | `fib-profile-p1` | `cb8f8c0` |
| P2 frames | `fib-opt-p2` | `6861194` |
| P3 contexts | `fib-opt-p3` | `67bb997` |
| P4 lexical | `fib-opt-p4` | `d8161b0` |
| P5 hash lookup | `fib-opt-p5` | `6a41848` |
| P6 profile | `fib-profile-p6` | `3219e42` |
| P6B compiler control | `fib-p6b-compiler-results` | `81b7d6d` |
| P7 density | `fib-p7-density-results` | `79a1be6` |
| P8 lazy hash | `fib-p8-lazy-hash-results` | `d40e6c8` |
| P9 dense frame | `fib-p9-frame-results` | `1282f0b` |
| P10A compiled S1 | `fib-p10a-compiled-s1-results` | `bf1edeb` |
| P10B registers | `fib-p10b-register-results` | `0ac3c46` |
| P10C HOST intrinsics | `fib-p10c-host-results` | `d1d0921` |
| P10D TOS cache | `fib-p10d-tos-results` | `c93e5db` |
| P10E TOS+NOS cache | `fib-p10e-nos-results` | `7bd42cb` |
| P10F fall-through | `fib-p10f-fallthrough-results` | *(this phase)* |
| Glon LaTeX v001–v003 (**deployed**: `/latex/` page) | *(untagged)* | `3bfabe9`, `6cdae85`, `e5df1a0` |
| GC worklist bound + fail-stop | *(untagged)* | `a1d0f8a` |
| `strings-ext.glon` optional string API | *(untagged)* | `96a0d13` |
| Pratt parser v004 (**experiment, not deployed**) | *(untagged)* | *(the commit adding `experiments/glon-pratt/`)* |
| Iterator vocabulary v001 (**experiment, not deployed**) | *(untagged)* | *(the commit adding `experiments/glon-iter/`)* |

**Glon LaTeX milestone (2026-11-06/07).** What is deployed and what is
experimental are different things:
- **Deployed** (GitHub Pages `/latex/`): the `l/` LaTeX vocabulary in Glon
  (v001), Chris Ross-Gill's `math.test.reb` figures rendered through KaTeX
  (v002), and the infix-to-Glon translator **written in JavaScript**
  (`web/infix.js`, v003). The page runs Glon in WASM; CI tests it on every
  publish.
- **Experimental, not deployed:** Pratt v004 (`experiments/glon-pratt/`), an
  infix parser written in Glon itself. It handles only a **subset** of v003's
  grammar (names, numbers, parentheses, unary minus, `+ - * / ^`), matches
  `infix.js` exactly on that subset (40 fixtures, 1,500 WASM differential
  checks), and is **not** a replacement for v003: it parses none of Chris's 17
  figures, and its limits under the 64K map are small (25-term chains, 15
  parenthesis levels, a 160-byte input cap). Its files are frozen by
  `FROZEN.sha256`. Its `s/span` is a byte-set scanner, which the standard
  `strings-ext.glon` calls `s/scan-set`; the standard `s/span` extracts a
  range.

## 6. Lessons learned

- The frozen substrate keeps proving sufficient: every milestone (debugger,
  tasks, GC, datatypes, four optimisation phases) landed with **zero** new S1
  primitives.
- Allocation/GC was removable from Fibonacci first (P2/P3); name resolution was
  next — lexical (P4, `T_BOUND`) and dynamic (P5, per-context hash index) are now
  both gone from the hot path.
- Fib is a microscope, not a specification: tiny one-binding contexts hide the
  win from lexical-slot access; a fixed cap-sized hash index is O(1) for the
  global scan but costs 33–43% more context memory.
- Stack sizing is real infrastructure: P3's context-on-return-stack forced the
  M1 task arena to be enlarged (see `FIB-OPT-P3-CONTEXTS.md`); P5's 64-cell
  context still fits the 30-deep multitasking regression.

## 7. Roadmap

```text
P5 complete
    ↓
profile current runtime
    ↓
choose next optimisation from evidence
    ↓
broader benchmark suite
    ↓
minimal browser/runtime surface
    ↓
Glon Shop
    ↓
programming-model experiments
       ├─ objects
       ├─ reactive/dataflow
       ├─ FBP
       ├─ actors
       └─ tuple-space / distributed Glon
```

- P4 and P5 are complete and retained; `fib-opt-p5` is the current optimisation
  baseline. P6 (`fib-profile-p6`) is a completed diagnostic phase; P6B
  (`fib-profile-p6b-compiler`) is a completed compiler-control phase; P7
  (`fib-opt-p7-density`) and P8 (`fib-opt-p8-lazy-ctx`) are completed evaluator-
  density phases.
- P6 profiled the remaining cost: 1.1B S1 opcode dispatches / 4560 per fib call,
  dominated by the memory-mapped register-access idiom (LIT/`@`/`!` = 76%) and
  HOST arithmetic (15%). P6B then measured the C-compiler factor alone: normal
  `-O2` removes ~2.1× (8.54 s → 4.00 s) — the opcode switch was already a jump
  table at `-O0`, so the win is register promotion + HOST inlining. P7 then
  densified the evaluator itself (tail-calls, dense `reduce`, dispatch
  reordering): −7.5% instructions (1.107B → 1.024B, 4560 → 4216 ops/call) and
  ~1.37× faster at `-O2`, with no S1 change. P8 then made the activation hash
  index threshold-lazy (`HASH_MIN = 4`): −9.5% instructions (1.024B → 926M,
  4216 → 3814 ops/call) by eliminating per-activation hash zeroing/insert for
  small contexts. P9 then densified the frame save/restore (fixed-offset field
  stores + one RP adjustment): −0.94% instructions (926M → 917M, 3814 → 3778
  ops/call) with no timing change — a negative result showing the `>R` RP
  traffic was not the bottleneck. **Conclusion: further interpreter-density
  passes will not change the performance class; the next experiment should
  compile the frozen S1 stream** (eliminate the `s1_run` switch dispatch and
  lower the memory-mapped registers to native code).
- P10A (`fib-opt-p10a-compiled-s1`) then measured that exact cost: a mechanical
  computed-goto compilation of the frozen S1 stream (memory-mapped registers
  and HOST untouched) is **~2.4× faster** — the interpreted layer (opcode fetch
  + decode + switch) costs ~2.4×. Compiled `fib 25` ≈ 1.8 s ≈ 18× R3. The
  remaining ~18× is the memory-mapped-register access + HOST dispatch +
  evaluator amplification, so the next experiment is **P10B register promotion
  + HOST intrinsic expansion** on top of the compiled-S1 baseline.
- P10B (`fib-opt-p10b-registers`) then promoted `IP`/`SP`/`RP` to C locals in
  the compiled path: **~5× faster than P10A**, `fib 25` ≈ 0.43 s ≈ **4.3× R3**.
  The memory-mapped register traffic was the dominant remaining cost after
  dispatch removal.   HOST (142.9M dispatches, unchanged) now dominates — the
  next experiment is **P10C HOST intrinsic expansion**.
- P10C (`fib-opt-p10c-host`) then lowered the pure arithmetic HOST ops inline:
  **no speedup (~1.0×)** — HOST dispatch was not the bottleneck; the remaining
  ~3.8× R3 gap is the data/return-stack cell memory traffic and the
  per-instruction computed-goto. P10D (`fib-opt-p10d-tos`) then cached the top
  data-stack cell: **~1.32×** (0.31 s, ~3.1× R3), a modest win. Next experiment:
  **P10E two-cell TOS/NOS caching** and/or **computed-goto elimination**.
- Continue the rule: **one architectural performance hypothesis per phase.**
- Compiled-S1 performance path: interpreted ~4.3 s → P10A ~2.0 s (dispatch
  removal 2.4×) → P10B ~0.43 s (register promotion ~5×) → P10C ~0.41 s
  (HOST inlining ~1.0×, negative) → P10D ~0.31 s (TOS cache 1.32×) → P10E
  ~0.29 s (TOS+NOS 1.08×) → P10F ~0.29 s (fall-through 1.05×, near-negative).
  Remaining ~2.9× R3 is spread across the operations themselves and the
  remaining `M[sp]`/`M[rp]` memory traffic — no single dominant lever; the
  compiled-S1 backend has reached diminishing returns on each isolated axis.
- The broader benchmark suite is: Fibonacci (recursion/call overhead), tight
  loop (evaluator/branch overhead), counter closure (captured mutation),
  block/list traversal (managed data), parser workload
  (parsing/backtracking/lookup), task ping-pong (context-switch cost).
- Distributed Glon is an architectural/research target, not a replacement for
  the nearer Glon Shop work.

## 8. Architectural headroom — multiple computational models

Glon need not commit to a single programming model. Different models may suit
different classes of problem and should be constructible **above the same frozen
substrate**.

Candidate models: ordinary procedural/functional Glon; objects/prototypes/
structured data; reactive programming; dataflow; flow-based programming (FBP);
actors/message passing; CSP/channel-style systems; tuple-space/blackboard
coordination; distributed agent systems; domain-specific dialects. These are not
mutually exclusive and may coexist in one application.

Likely fits: ordinary Glon for algorithms/glue; objects for domain state;
reactive/dataflow for GUI state; FBP for pipelines; green tasks for local
asynchronous work; the tuple space for distributed coordination; contracts for
subsystem boundaries; HOST for external machinery.

Principle: **choose the computational model to fit the problem, not one model
imposed by the language designer.** An open research goal is to test how many
such models express cleanly without modifying S1.

Related principles (see `docs/distributed-glon-agents.md`):

- **A shared space without contracts permits coordination but not reliable
  governance. Contracts define what may be exchanged, who may act, what
  completion means, and what authority is granted.**
- **Distributed Glon separates computational semantics from transport topology:
  a Glon program expresses the work and its contract; HOST determines whether
  the participant is local, remote, CPU, GPU, Jetson or another machine.**
- **The BBS was the naturally evolved prototype; structured tuple-space
  coordination is the deliberate design.**

## 9. Distributed Glon (design direction)

The same philosophy that permits several computational models above one frozen
local substrate can permit many Glon instances to cooperate above an abstract
distributed coordination space. The minimal shared-space operations are
`put`/`take`/`read`/`watch` (publish, atomically claim, observe, react), with
claim/lease semantics for failure recovery, capability-limited federation rather
than unrestricted trust, and contracts (data/behavioural/security) as the
mandatory boundary between otherwise-independent computational models. Not yet
implemented — see `docs/distributed-glon-agents.md` for the full design.

## 10. Glon Shop application target

Post-optimisation application target: **Glon Shop**, a small browser shop
demonstrating a persistent Glon/S1 WASM interpreter.

```text
browser
    ↓
persistent Glon/S1 WASM
    ↓
Glon shop logic / small web dialect
    ↓
thin HOST/JavaScript bridge
    ↓
DOM / fetch / history / browser events
    ↓
small HTTP API
    ↓
optional DynamoDB / backend database
```

Primary demonstrations: instantiate Glon/S1 WASM once; fetch/display a product
catalogue; product detail; cart; cart persists in Glon state while navigating;
partial-page navigation; browser events invoke Glon behaviour; async fetch can
suspend/resume Glon execution; simple order submission; JavaScript restricted
to thin HOST bridging.

Browser machinery stays in the browser — do not implement in Glon unless
justified: DOM engine, HTML parser, virtual DOM, HTTP stack, TLS, a JavaScript
clone, or a database engine. Likely missing application-facing facilities:
richer UTF-8/string ops, binary values later, collection conveniences, JSON,
URL handling, a fetch bridge, a small DOM bridge, an event bridge,
history/navigation.

Principle: **let the shop reveal what Glon actually needs rather than adding
language facilities speculatively.** Full specification: `docs/glon-shop-product-spec.md`.

## 10a. AvP G5g execution-cost investigation (2026-11-14)

G5g measured the AvP renderer rather than changing it. The G5f wall regression
was traced to host C build layout, not to the wall or row algorithm: the same
wall stage executed 33,377,988 S1 operations/frame at both 103.7 ms and
136.6 ms depending on the host binary composition. G5f's row compiler was
confirmed (16.62M → 5.19M S1 operations/frame).

An isolated benchmark outside the game loader measured S1 primitives at about
1.6–3.1 ns each, Glon recursion at 22–33 µs/level, a 160-ray/10-wall Glon
workload at 112 ms median versus 0.00126 ms native C, and identical checksums.
A reversible stationary-view cache cut idle frame production from ~168 ms to
~7 ms, but input-to-visible update remained a full render. The loader frontier
was measured at 638 free cells with the game contributing no masm code.
All tests, including the new stationary-cache tests and frozen-S1 check,
passed. Full report: `experiments/glon-doom/G5G-INVESTIGATION.md`.

## 10b. AvP G5h prepared wall execution (2026-11-14)

G5h showed that the existing seven-primitive substrate can execute the wall
calculation far more efficiently when the repeated evaluator structure is
prepared with the existing `masm` lowerer. The experimental `--raw-wall` path
reduced wall S1 operations/frame from 33,377,988 to 4,555,404 (86.4%) and HOST
calls/frame from 6,014,444 to 846,833 (85.9%). Textured FPS improved from 6.2
to 19.5–20.3; simple from 6.7 to ~30.4.

The prepared worker adds ~170 loader cells and ~1,702 code cells, leaving 478
loader cells and 1,300 code cells. It uses only frozen S1 primitives and the
existing RAW/CALL macros. The complete default self-test passes through the raw
path. Full report: `experiments/glon-doom/G5H-INVESTIGATION.md`.

## 10c. AvP G5i Alien sprites and visual diagnosis (2026-11-14)

G5i replaced the geometric Alien with five original 64x128 transparent
pixel-art frames (idle, two walk frames, attack, side), rendered with alpha
blending, nearest sampling, distance shading and simulation-tick animation.
Glon still owns the Alien's position, state, door/LOS occlusion and projected
rectangle. Sprite cost is 0.10–0.11 ms when visible; raw-wall textured
performance remains about 21.8 FPS, with unchanged 4,555,404 wall S1 ops and
846,833 HOST calls per frame.

The requested Alien reference sheet was absent; the supplied environment
contact sheet has no Alien art, so all frames are original. A checker diagnostic
found no wall-strip gaps; the remaining blockiness is low internal resolution,
3x nearest scaling, repeated 64x64 tiles and coarse shading. Bilinear final
scaling is optional and does not replace the deferred G5j environmental review.
Full report: `experiments/glon-doom/G5I-INVESTIGATION.md`.

## 10d. AvP G5j wall tiling diagnosis (2026-11-14)

G5j traced the Tetris-like walls to non-tileable 64x64 G5d contact-sheet crops,
not primarily to ray count or resolution. Opposite-edge RGB differences were
160–414 for the old wall textures versus 0.4–7.7 for two new original seamless
textures. The UV checker showed no hidden strip gaps. New textures remove the
repeated hard seams; smooth shading removes some banding.

Configuration A (320x200, 160 rays) remains supported. 320 rays is blocked by
the loader cost of four hosted ray source blocks (478 free); 640x400 requires
parallel Glon projection/texrow work. Textured performance remains 19.6–21.7
FPS across new/smooth variants, above 15 FPS. Raw wall and Alien paths are
preserved. Full report: `experiments/glon-doom/G5J-INVESTIGATION.md`.

## 10e. AvP G5k flat surfaces, clutter and cover (2026-11-14)

G5k replaced the expensive floor/ceiling texrow pass with an optional cheap
depth gradient. Flat mode removed about 19 ms of floor work and raised raw-wall
textured performance from 20.6 to 33.2 FPS. Six compact Glon-defined industrial
props added shared projection/collision and depth-sorted sprites; the
flat+objects mode measured 27.5 FPS, spending roughly 6 ms on objects and
collision while retaining a net saving. The Alien can be hidden behind a crate
and emerge around it; player and Alien object collision are tested.

Object-vs-wall occlusion is screen/door-state based rather than per-pixel; this
limitation is documented. The object module is separate and does not affect
the default loader. Full report: `experiments/glon-doom/G5K-INVESTIGATION.md`.

## 10f. AvP G5l OpenGL renderer (2026-11-14)

G5l added an explicit SDL/OpenGL backend on the verified WSLg D3D12 AMD Radeon
device. Static level geometry/textures are uploaded once; Glon supplies camera,
door, object, Alien and light-phase state each frame. OpenGL rendered 60.0 FPS
at 320x200, 62.4 at 640x400 and 57.7 at 960x600 with objects, versus 27.5 FPS
for the G5k CPU reference. Ceiling illumination, a subtle Glon-controlled pulse,
depth occlusion, door occlusion, transparent Alien/object sprites and CPU
fallback were retained.

Static geometry is currently a renderer-side ABI copy; moving it into a compact
Glon scene block is the next architectural cleanup. Sound remains a proposed
event interface. Full report: `experiments/glon-doom/G5L-INVESTIGATION.md`.

## 10g. AvP G5m playable OpenGL and creature replacement (2026-11-14)

G5m connected the OpenGL scene to the normal keyboard/fixed-timestep loop, made
GL the default with CPU fallback and explicit `--renderer`, fixed GL texture row
orientation, and replaced the cartoon Alien with a 128x192 original
biomechanical six-frame creature set. Real WSLg key events verified W movement, one-shot E door opening, Right turn
and D strafe on both GL and CPU. GL with objects measured 66-67 FPS at 640x400,
57.7 at 960x600, versus CPU 27.5. The E double-trigger and turn-mask bugs are
fixed and covered by `--input-test`; the missing GL motion tracker is restored
by a shared Glon-state blip mapping and depth-disabled HUD overlay, covered by
`--tracker-test`. GL windows now use actual drawable-size viewport/projection
with a capped circular HUD; maximized/non-16:10 resize was verified. The current
creature still fails the final art gate; `ALIEN-ART-SPEC.md` records the
requirement and the need for separately produced artwork. The manual procedure and remaining
static-geometry duplication are documented. Full report:
`experiments/glon-doom/G5M-INVESTIGATION.md`.

## 10h. AvP G5n industrial corridor greybox (2026-11-14)

G5n replaced the flat GL corridor with real 3D architectural geometry:
recessed wall panels, structural ribs, service housings, pipes, ceiling light
fixtures, floor plates/grates/drains, framed bulkheads and 3D props. The
approved corridor reference was used only as art direction; all current
materials are explicitly temporary flat solids and the visual-quality gate
remains open. Final material assets are specified in `G5N-ASSETS.md`.

GL performance measured 31–46 FPS at 640x400 and 36.2 FPS at 960x600. Frozen
S1, the 64K map, controls, doors, collision, tracker/resize behavior and Alien
state are unchanged. Full report: `experiments/glon-doom/G5N-CORRIDOR-REPORT.md`.

## 10i. AvP G5o corridor artwork pipeline (2026-11-14)

The supplied prototype art pack was installed under `assets/corridor/` with a
generated runtime-array pipeline. Recessed-wall and far-bulkhead materials
materially improve the corridor; the floor material is stretched/low-contrast
and all three source images are non-seamless (edge deltas 45–471 RGB units).
Only three of fourteen materials are installed; the artwork gate remains open.
GL measured 37.6–56.4 FPS at 640×400 and 51.1 FPS at 960×600. Full report:
`experiments/glon-doom/G5O-ART-PIPELINE-REPORT.md`.

## 10j. AvP G5p corridor composition (2026-11-14)

G5p added recessed framed/grille ceiling fixtures, world-scaled deck plates with
edge drainage, and smaller wall-mounted props while preserving the centre lane
and all gameplay state. It is visually closer to the references but not final:
the floor/ceiling/prop materials remain prototype or placeholder. Performance
fell to about 32 FPS at 960×600 from G5o's ~51 FPS due to immediate-mode
geometry; batching remains future work. Full report:
`experiments/glon-doom/G5P-CORRIDOR-REPORT.md`.

## 10k. AvP G5p corrective investigation (2026-11-14)

Flat spawn/doorway surfaces were caused by missing material assignments, not
occlusion; existing textured wall/floor helpers now cover room and corridor
base surfaces, both door faces, and lower housings. Corridor CPU submission is
only ~0.5–0.9 ms; a display-list cache was rejected after falling below 1 FPS
on WSLg D3D12. Forced `glFinish` was removed from normal play (opt-in with
`GLON_FINISH=1`). Matched 960×600 performance is 51–62 FPS, approximately G5o;
remaining time is Glon tick and state extraction. Full report:
`experiments/glon-doom/G5P-CORRECTIVE-REPORT.md`.

## 10l. AvP G5q Alien reference sprites (2026-11-14)

Five transparent poses from the G5q reference sheet replace the procedural Alien
textures, with a common scale, foot baseline and foot pivot. Existing AI,
collision, state selection and timing are unchanged. Only idle, two walk phases,
attack and side were converted; full turn/hit/death sequences remain missing
artwork. The concept sheet is not a validated fixed-grid atlas. Full report:
`experiments/glon-doom/G5Q-ALIEN-REPORT.md`.

## 10m. AvP G5r pulse-rifle reference integration (2026-11-14)

The pulse-rifle/hand was manually masked from an opaque corridor reference into
a transparent 768×406 sprite. The baked `60` was removed and Glon now owns
`doom/ammo`, displayed live by OpenGL. This is a static weapon overlay; firing,
reload and the other three weapons are not implemented. Full report:
`experiments/glon-doom/G5R-WEAPON-REPORT.md`.

## 10n. AvP G5s directional Alien integration (2026-11-14)

Seven native-resolution directional Alien poses replace the five side-facing G5q
frames. Head-on approaches now use frontal walk artwork chosen from actual
movement and camera-relative direction; three-quarter, side, rear and attack
paths are wired without changing AI or collision. The G5r pulse rifle and live
ammunition display remain visible. Directional acceptance passes; close-up
resolution still fails because the source poses are only 188–268 px tall. Full
report: `experiments/glon-doom/G5S-ALIEN-REPORT.md`.

## 11. Detailed documents

- `README.md` — project intro.
- `DESIGN.md` — normative design principles (the Substrate Principle; the
  persistent interpreter/application model).
- `R0-S1-PHASE1.md`, `R0-S1-RESULTS.md`, `R0-ARCHITECTURE.md` — R0-on-S1.
- `M1-MULTITASKING-RESULTS.md`, `M2-GC-DESIGN.md`, `M3-DATATYPE-DESIGN.md`,
  `M3D-MANAGED-BLOCK-DESIGN.md`, `DEBUGGER-D1-*.md`, `W2-STANDALONE-WASM-RESULTS.md`
  — milestone design/results.
- `FIB-PROFILE-P1.md`, `FIB-OPT-P2-FRAMES.md`, `FIB-OPT-P3-CONTEXTS.md` —
  optimisation phases.
- `FIB-OPT-P4-LEX.md`, `FIB-OPT-P4-RESULTS.md` — P4.
- `FIB-OPT-P5-HASH-LOOKUP.md`, `FIB-OPT-P5-RESULTS.md` — P5 (current baseline).
- `FIB-OPT-P6-PROFILE.md` — P6 diagnostic profile (where the ~9 s goes).
- `FIB-OPT-P6B-COMPILER.md` — P6B compiler-optimisation control (the `-O` factor).
- `FIB-OPT-P7-DENSITY.md`, `FIB-OPT-P7-RESULTS.md` — P7 evaluator-density pass.
- `FIB-OPT-P8-LAZY-HASH.md`, `FIB-OPT-P8-RESULTS.md` — P8 lazy activation hash.
- `FIB-OPT-P9-FRAMES.md`, `FIB-OPT-P9-RESULTS.md` — P9 dense activation frame.
- `FIB-OPT-P10A-COMPILED-S1.md`, `FIB-OPT-P10A-RESULTS.md` — P10A compiled-S1 baseline.
- `FIB-OPT-P10B-REGISTERS.md`, `FIB-OPT-P10B-RESULTS.md` — P10B register promotion.
- `FIB-OPT-P10C-HOST.md`, `FIB-OPT-P10C-RESULTS.md` — P10C HOST intrinsic expansion.
- `FIB-OPT-P10D-TOS.md`, `FIB-OPT-P10D-RESULTS.md` — P10D single TOS cache.
- `FIB-OPT-P10E-NOS.md`, `FIB-OPT-P10E-RESULTS.md` — P10E two-cell TOS+NOS cache.
- `FIB-OPT-P10F-FALLTHROUGH.md`, `FIB-OPT-P10F-RESULTS.md` — P10F sequential fall-through.
- `R3-FIB-COMPARISON.md` — local Rebol3 vs Glon P5 Fibonacci benchmark.
- `GLON-ARCHITECTURE-MEMORY.md` — architectural decisions, measurements and
  proposals (the memory map, capacities, vocabularies and experiments).
- `experiments/glon-latex/` — the deployed LaTeX vocabulary and `/latex/` page.
- `experiments/glon-pratt/GLON-PRATT-V004.md` — the Pratt parser experiment.
- `experiments/glon-iter/GLON-ITER-V001.md` — the iterator vocabulary
  experiment (`it/`, and an `lx/` lexer that matches v004's tokens).
- `docs/glon-shop-product-spec.md` — Glon Shop (browser/shop application target).
- `docs/distributed-glon-agents.md` — distributed/federated agent architecture.

## 10o. AvP G5t engineering room (2026-11-14)

One room — the spawn room — is now a distinct engineering compartment. The
renderer adds a front-facing turbine/generator with an orange rotor, yellow
guardrails, two coolant vessels with valves, service cabinets, a control bank,
recessed wall bays, ventilation grilles, overhead pipework/cable trays and
ceiling fixtures. Corridors, deck material, G5s Alien artwork/AI, G5r rifle and
ammo, tracker, doors, controls, Glon collision and frozen S1 are unchanged.
`--gl-rooms DIR W H [objects] [plain]` captures the room and reproduces the
plain G5s room from the same poses. See `experiments/glon-doom/G5T-ROOMS-REPORT.md`.

## 10p. AvP G5u Alien navigation and room accessibility (2026-11-14)

The G5t engineering room is the normal spawn room, not a separate location:
normal player start `(320,320)`, Alien `(1120,320)`, closed door. The original
normal camera faced the closed door and showed only side detail; G5u makes the
ordinary GL launch face `angle=240` so the room and door are both visible.
`doom/start-angle` remains 0 for tests, trace and scripted captures.

The reported barrel incident reproduced deterministically: with the player just
inside the room and the Alien behind the `(940,370)` barrel, x movement was
rejected and y movement became zero once aligned, leaving the Alien stationary
at `(968,352)` for hundreds of ticks. `doom.glon` now adds a compact bounded
sidestep that uses existing collision checks and resumes pursuit after clearing
the obstacle. Glon remains authoritative; no map, collider, AI state enum or frozen
S1 change was made. Full report: `experiments/glon-doom/G5U-NAVIGATION-REPORT.md`.

## 10q. AvP G5v engineering-room materials (2026-11-14)

The engineering room now uses the corridor's existing recessed-panel and
weathered-steel textures through the established texture path, with the room's
panel faces re-exposed additively to recover their dark albedo. Large machinery
uses cropped bulkhead steel; pipes use flat-lit metal with couplings and
hangers; rails carry varied worn paint and dark brackets. The turbine has a
metal bolt ring, stronger warm core/floor glow, and soot/oil stains. Cool
overhead rails and baked panel washes replace the previous uniform flat
lighting. No textures were added, no corridor pixels changed, and no gameplay,
frozen-S1 or VM semantics changed.

Matched 960x600 medians improved from G5u's 84.5/54.9 FPS to 91.2/60.1 FPS
(no objects/objects). Full report: `experiments/glon-doom/G5V-ROOM-MATERIALS-REPORT.md`.

## 10r. AvP G5w machinery textures (2026-11-14)

The engineering machinery now has actual curved-surface texture coverage. The
old `gl_cyl_*`, `gl_disc_*`, `gl_turbine_face` and pipe helpers disabled
texturing, set a flat colour and emitted no texture coordinates. G5w added
smooth cylindrical UV helpers for X/Y/Z cylinders, annular UVs for the turbine
housing, planar caps and valve faces, and static safe crops from the existing
wall/floor art. The turbine drum and ring, both coolant vessels, caps, valves
and overhead/wall pipe bodies are now genuinely textured. The A-3 corridor
remains pixel-identical; no frozen S1, gameplay or VM code changed.

Matched 960x600 medians were 91.1/60.4 FPS (no objects/objects), effectively
level with the verified G5v result. Full report:
`experiments/glon-doom/G5W-MACHINERY-TEXTURES-REPORT.md`.

## 10s. AvP G5x high-resolution blast door (2026-11-14)

The spawn-room door now uses native-resolution leaf crops from the supplied
concept sheet (450×785 and 410×785), replacing the embedded 64×64 texture. It
is an 8-unit-thick two-leaf slab in a deep casing with side pockets; leaf travel
is driven directly by Glon's `door_open`, so partial/opening/fully-open views
agree with the unchanged collision threshold. The leaf art is loaded once from
raw RGB assets; the initial embedded-array version was rejected because the
2.7 MB of static data shifted `.bss` and measurably slowed the benchmark.

Matched 960×600 medians were 82.1/53.4 FPS versus G5w's 81.9/54.0, with loader
and gameplay semantics unchanged. Full report:
`experiments/glon-doom/G5X-BLAST-DOOR-REPORT.md`.

## 10t. AvP G5x2 native-resolution blast-door leaves (2026-11-15)

The G5x leaves are replaced by the two supplied 1070×1470 industrial door
images. The runtime art keeps the 64×112 face aspect by trimming 230 pixels
from each outer edge, yielding two 840×1470 leaves with the inner seam edges
retained; no stretching, mirroring or upscaling is used. Texel density rises
from about 7.0 to 13.125 per world unit. Geometry, leaf travel, collision,
casing, pockets, locker housing, Alien navigation and frozen S1 are unchanged.
The worktree is the permanent `/mnt/d/repos/glon-worktrees/glon-avp-g5x2`.

Sampling remains the renderer's `GL_LINEAR` path, now with `GL_CLAMP_TO_EDGE`
so the seam edges cannot bleed into the opposite edge. Mipmapping was measured
and rejected: it raised object-mode tick time from about 8.9 to 11.5 ms and
dropped median FPS to roughly 55–59 on the WSLg D3D12 driver.

Randomized interleaved 180-frame A/B at 960×600: object mode 67.0 → 65.2 FPS
median, within the observed spread and about 2.7% lower; no-object mode
98.2 → 106.9 FPS in the same session but highly variable. Tick time was
effectively unchanged. The executable remains 6,121,456 bytes; loader/heap
remain 53,705/54,569 and 33,440/33,600. GPU texture memory rises by 7,178,000
bytes to 9,878,400. Full report:
`experiments/glon-doom/G5X2-DOOR-TEXTURE-REPORT.md`; before/after evidence is
under `experiments/glon-doom/evidence/g5x2/`.

## 10u. AvP G5y engineering-room cabinet and ceiling detail (2026-11-15)

The engineering-room cabinet fronts had a full-height near-black strip at 48%
of each south cabinet's width. It was an intentional double-door centre stile
with almost no metallic detail; it also ran through the centred vent of the
reused panel overlay, so it read as unfinished geometry. The cabinets now use a
single-door read with steel jambs, top/bottom rails, three hinges and an edge
pull clear of the vent. The east cabinets' panel overlay was buried inside the
cabinet body at `x+0.1`; it now sits in front at `x-0.1`, and the east pull was
moved to the latch edge. Cabinet positions and collision are unchanged.

The room ceiling now reuses the existing 64x64 `tex_ceiling_panel` as a
room-only 6x4 recessed panel layer at `z=127.35`, with 1.3-unit seams exposing
the original dark plane, a perimeter ledge, two ventilation grilles and a
subtle cool bounce. The base world ceiling, structural beams, pipes, trays and
light housings are unchanged; no floor texture was copied and no collision
changed.

The G5y worktree is the permanent `/mnt/d/repos/glon-worktrees/glon-avp-g5y`,
based on G5x2 `133d5b0`; implementation `5c0ef85`. Full `make test` passes,
including frozen S1 at `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

The final executable is 6,146,536 bytes (+25,080 from G5x2; +20,648 from the
capture-only diagnostic baseline). GL texture memory rises by exactly 16,384
bytes to 9,894,784 for one 64x64 RGBA ceiling texture. Loader/heap are
unchanged. Interleaved old/new medians: standard 960x600 object benchmark
52.7 -> 54.2 FPS; room-detail 960x600 209.4 -> 218.5 FPS; room-detail
1920x1080 122.8 -> 120.4 FPS (-1.9%, ranges 101.3-134.1 vs 104.5-133.2, so
within run-to-run spread). Full report:
`experiments/glon-doom/G5Y-ENGINEERING-DETAIL-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g5y/`.

## 10v. AvP G5z GLON CORPORATION industrial equipment (2026-11-15)

The corridor storage props are six fixed scenery records in
`experiments/glon-doom/objects.glon`: two red drums, two olive-green crates, a
grey cabinet and a low green container. They are not movable cargo. Object-mode
collision uses their original rectangular extents through `doom/check-objects`;
`doom/objects-on` defaults off and is enabled only for object mode. G5z changes
only the OpenGL renderer.

The drums and crates now use textured painted steel, reinforced corners,
recessed lids/panels, bands, handles, fasteners, rust runs and stencilled GLON
markings. The engineering control bank replaces flat coloured rectangles with
recessed screened displays, bezels, screws, instrument graphics, a retained
six-pair red/green status strip and a GLON manufacturer plate. All labels and
instrument panels come from one generated 512x256 RGBA atlas (524,288 bytes);
the displays are decorative and do not track game state.

The G5z worktree is the permanent `/mnt/d/repos/glon-worktrees/glon-avp-g5z`,
based on G5y `94699eb`; implementation `ff2ea47`. Full `make test` passes,
including frozen S1 at `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

The final executable is 6,172,112 bytes (+25,576 from G5y; +21,120 from the
diagnostic baseline). GL texture memory rises to 10,419,072 bytes. Matching
same-session medians: standard 960x600 object benchmark 42.1 -> 45.8 FPS;
control-bank pose 116.3 -> 115.8 FPS; container-only pose 115.6 -> 102.2 FPS at
960x600 and 84.5 -> 73.4 FPS at 1920x1080, a localized fill-rate cost from the
new textured surfaces (still above 65 FPS). Full report:
`experiments/glon-doom/G5Z-GLON-CORPORATION-REPORT.md`; matched evidence under
`experiments/glon-doom/evidence/g5z/`.


## 10w. AvP G6a spaceship ambient audio (2026-11-15)

The user-supplied `g5y.zip` pack contains two continuous ambient WAVs:
`ship_ambience_loop.wav` (24 s) and `ventilation_loop.wav` (12 s), both mono
44.1 kHz PCM s16le. G6a copies those files unchanged into
`experiments/glon-doom/assets/audio/` and uses SDL2 audio, already linked by
the host, to play them as two mixed layers. No new audio library was added and
the remaining effects in the pack are intentionally not integrated.

Each source is converted to 44.1 kHz S16 and given a precomputed loop
crossfade (1.0 s ship, 0.5 s ventilation) so the loop wrap is continuous in
the sample stream; the resulting loop lengths are 23.0 s and 11.5 s. The SDL
callback mixes both layers at 44.1 kHz stereo with a 1024-frame buffer. Default
ambient volume is 60%; `M` toggles mute, `[`/`]` adjust by 5, and
`--ambient-volume 0..100` / `--no-audio` set the launch defaults. Audio starts
only in the interactive GL/CPU loops, after session setup, and is closed before
`SDL_Quit`.

The G6a worktree is the permanent `/mnt/d/repos/glon-worktrees/glon-avp-g6a`,
based on G5z `6168609`; implementation `69614a6`. Full `make test` passes,
including the new audio asset check and `--audio-test`, and frozen S1 at
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

The final executable is 6,181,624 bytes (+9,512 from G5z). The two WAV assets
occupy 3,175,288 bytes on disk; decoded loop memory is 3,042,900 bytes. The
mixer costs about 0.003-0.005 ms per 1024-frame block (23.22 ms budget). Ten
360-frame interactive smoke runs gave a median of 82.1 FPS with audio versus
86.1 FPS without (-4.6%, overlapping 58.1-96.0 vs 66.8-93.9 ranges); no render
path changed. The audio device test opened the real PulseAudio device and shut
down cleanly, and an unavailable driver fell back gracefully. Playback was
verified programmatically, not by listening. Full report:
`experiments/glon-doom/G6A-AMBIENT-AUDIO-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6a/`.


## 10x. G6a ambience replaced with Freesound 873687 (2026-11-15)

The initial G6a synthetic ship/ventilation ambience was replaced after the
user confirmed it was still the audible bed. The active asset is now a
converted version of Freesound 873687, "Alien Spaceship Interior Ambience 04
Sci-Fi Engine Hum & Electronics" by Tommaso Motteran, licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). The source is 24-bit stereo
44.1 kHz, 34.000068 s; it was converted to 16-bit mono 44.1 kHz and is looped
by the existing runtime crossfade engine (1.0 s), giving a 33.000068 s played
loop. The old synthetic ship and ventilation files were deleted, so no old
hiss is layered underneath. Credit and modification details are in
`experiments/glon-doom/assets/audio/SOURCE.txt`, the README and the report.

Replacement implementation `42230b3`. The mixer, volume/mute controls, device
fallback and gameplay are unchanged. The runtime asset is 2,998,920 bytes;
decoded loop memory is 1,455,303 * 2 = 2,910,606 bytes. The executable is
6,181,632 bytes. Six 360-frame interactive smoke medians were 110.8 FPS with
audio versus 124.0 FPS without (-10.6%, overlapping 102.0-134.8 vs
108.5-146.5 ranges); mixer cost remains about 0.004 ms per 23.22 ms block. The
real PulseAudio device opened and closed cleanly; unavailable and dummy drivers
also behaved. Full `make test` passes, frozen S1 unchanged at
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`. Playback was again verified
programmatically, not by listening. Full report:
`experiments/glon-doom/G6A-AMBIENT-AUDIO-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6a/`.


## 10y. AvP G6b event-driven sound effects (2026-11-15)

G6a's Freesound 873687 ambient loop is retained unchanged. G6b extends the
single SDL2 mixer with six event clips, an 8-voice pool, exclusive door/Alien
voices with a 125 ms replacement fade, master mute/volume and graceful
no-device handling. Sources and licences are recorded in
`experiments/glon-doom/assets/audio/sfx/SOURCE.txt`:

- 799198 kentspublicdomain, lab door open/close, CC0; split into two 2.2 s
  sections.
- 737275 Mastersoundboy2005, alien roar/scream, CC0.
- 850829 Heretic4522, sci-fi LMG shot, CC0; 0.65 s single-shot excerpt.
- 620830 F.M.Audio, low metal thud, CC BY 4.0; 1.2 s excerpt.
- 530486 Rickplayer, metal impact, CC0; 0.9 s excerpt.

All are now 16-bit mono 44.1 kHz WAVs. Door sounds start on actual
`door_open`/`door_target` motion transitions and reverse without stacking.
Alien shrieks use detection/attack transitions, a 2.2 s cooldown and distance
attenuation. Wall/cargo collisions use input plus resolved-position blocking;
cargo is classified with the existing object extents, with a 350 ms cooldown
and cargo priority to avoid duplicate sounds. The G5r weapon has no gameplay
firing, so `F`/left mouse is an explicitly documented presentation-only rifle
preview; no ammo, damage, AI, collision or Glon semantics change.

The G6b worktree is the permanent `/mnt/d/repos/glon-worktrees/glon-avp-g6b`,
based on G6a `f816ab5`; implementation `ea2b670`. Full `make test` passes,
including `check_g6b_audio.py`, `--audio-test`, `--sfx-test`, the new input
check and frozen S1 at `f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

The final executable is 6,190,464 bytes (+8,832 from G6a). Assets are
3,821,200 bytes on disk; runtime decoded audio is 3,732,340 bytes (ambient
played-loop 2,910,606 + SFX 821,734). Six 360-frame graphical smoke runs gave
a median 172.1 FPS with audio versus 180.9 without (-4.9%, overlapping
159.3-178.8 vs 169.1-187.1 ranges); mixer cost with ambient plus 8 voices was
about 0.007-0.009 ms per 23.22 ms block. PulseAudio played all six effects and
the unavailable-driver path continued gracefully. Playback was verified
programmatically, not by listening. Full report:
`experiments/glon-doom/G6B-SOUND-EFFECTS-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6b/`.

## 10z. AvP G6b.1 interactive sound fixes (2026-11-15)

G6b automated tests passed but the user playtest found a ~1 s rifle delay and
missing door-opening/wall sounds. Diagnosis found three concrete defects:

- `SFX_DOOR_OPEN` was enum value zero and the dispatch used `if (ev)`, so the
  opening request was discarded. The enum now has an explicit `SFX_NONE=0`
  sentinel; opening and closing both reach the mixer.
- Wall/cargo detection required the entire position to be unchanged. The Glon
  movement resolver now reports a per-tick `doom/player-hit` flag when either
  axis is blocked, so diagonal/one-axis impacts are detected. The flag is
  reporting-only; movement, collision extents and AI are unchanged.
- Cargo and Alien clips had 79/64 ms of leading silence and low effect gains.
  They were trimmed to about 14 ms onset; door/Alien/rifle/wall/cargo gains
  were rebalanced upward.

The software input→request→callback path was already on the frame of input and
0.1–19 ms in the trace; the user-observed ~1 s was therefore downstream. G6b.1
reduces the SDL callback buffer from 1024 to 256 frames and requests
`PULSE_LATENCY_MSEC=25` when unset. This is a measured software-path change;
speaker/server latency was not captured reliably and requires a new user
playtest.

Interrupted/reversed door motion still replaces the exclusive door voice with
a 125 ms fade. The rifle remains a presentation-only F/LMB preview because G5r
has no actual firing mechanic.

The G6b.1 worktree is the permanent
`/mnt/d/repos/glon-worktrees/glon-avp-g6b1`, based on G6b `b37f66e`;
implementation `88bdc6f`. Full `make test` passes, including the new
`--audio-e2e` test that exercises F input, E activation, tick-into-wall and
tick-into-cargo with nonzero PCM, plus frozen S1 at
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`.

The executable is 6,198,952 bytes (+8,488 from G6b). Audio assets are
3,811,498 bytes on disk; runtime decoded audio is 3,722,638 bytes. Six
360-frame graphical smoke medians were 132.0 FPS with audio and 139.2 without
(-5.2%, overlapping 111.3–136.1 vs 132.9–161.1). The ambient-plus-8-voice mixer
costs about 0.002 ms per 256-frame block (5.80 ms budget). A graphical
`--sfx-smoke` run with real F/E/W events produced F, door-open, door-close,
wall and cargo requests and callbacks. Playback was not subjectively verified.
Full report: `experiments/glon-doom/G6B1-SOUND-FIX-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6b1/`.

## 10aa. AvP G6c portal animation and RDPSink latency diagnosis (2026-11-15)

The engineering-room turbine's flat orange inner face is now a procedural
liquid-energy surface drawn inside `gl_turbine_face`: a warm plasma bed,
orange/blue-white ripples, rotating shimmer bands and sparse blue-white/orange
electrical arcs. All geometry stays inside radius 0.52 of the 54-unit rotor
face; the outer drum, spokes, hub, railings and room are unchanged. Animation
uses `sim_tick` time. `--portal-test` verifies 7,018 changed pixels in a
contained 960x600 mask; portal-only 180-frame runs measured 171–216 FPS at
960x600 and 109–134 FPS at 1920x1080.

Audio was re-diagnosed. Source onsets are immediate (rifle 0.023 ms, door open
8.957 ms, door close 1.043 ms after re-cut, wall 0.317 ms, Alien/cargo 14.1
ms), and the game request-to-callback path is under 9 ms. The remaining delay
is the WSLg PulseAudio sink: `pa_sinks` reports **RDPSink** with 1209.40 ms
reported latency (configured 6.26 ms), and the stream probe reports 20.32 ms
buffer + 628.42 ms sink = 648.74 ms. This matches the user's observed ~1 s and
cannot be removed from the application. No arbitrary offset was added. The
door close clip was re-cut from source 3.15–4.35 s to remove 1.7 s of quiet
pre-slam mechanism, leaving the final impact about 0.75 s into the clip.

The G6c worktree is `/mnt/d/repos/glon-worktrees/glon-avp-g6c`, based on G6b.1
`a9e0a05`. Full `make test`, `--audio-e2e`, `--portal-test`, graphical
`--portal-smoke`, PulseAudio and no-device paths pass; frozen S1 unchanged at
`f90496c26dc45c7a387d8fc8639cd2781507d3d2`. Playback was not subjectively
judged. Full report: `experiments/glon-doom/G6C-PORTAL-AUDIO-REPORT.md`;
evidence under `experiments/glon-doom/evidence/g6c/`.

## 10ab. AvP G6d native Windows x86-64 port (2026-11-15)

The G6c game host was cross-compiled to Windows x86-64 with a standalone Zig
0.13.0 toolchain and SDL2 2.30.9 MinGW libraries; no system-wide SDK install
was used. The game source, Glon runtime/programs, assets, portal, rifle
presentation and audio-event behaviour are unchanged. The only new platform
source is `platform_win.h`: Windows `clock_gettime`, `_putenv_s`/`setenv`,
header macro cleanup, conditional POSIX includes, Windows root path, a
`tmpfile`/`_dup` capture backend and 64-bit timestamp variables (MinGW `long`
is 32-bit). A portable distribution is under `dist/windows/` with
`doom.exe`, `SDL2.dll`, runtime assets, licences, attribution and
`run-g6d.bat`.

Toolchain: Zig 0.13.0 under `/home/graham/.cache/glon-g6d`, SDL2 2.30.9
MinGW package under `.deps/` (ignored). The Windows PE is 6,546,432 bytes;
the distribution is 22,075,065 bytes. The Linux build remains 6,203,168
bytes and full `make test` passes, frozen S1 unchanged.

The PE was executed as a native Windows process through WSL Windows interop
(not Wine). Windows OpenGL/AMD and **WASAPI** initialized; native self-test,
input, audio, SFX, E2E, portal test, portal shots and graphical portal smoke
passed. WASAPI reported a 10 ms default period, 3 ms minimum, 1056-frame
buffer (~22 ms at 48 kHz) and 0 ms stream latency; request-to-callback traces
were 0.66-9.29 ms. This removes the WSLg RDPSink path for the experiment;
physical Windows input/acoustic playtest is still unverified. Full report:
`experiments/glon-doom/G6D-WINDOWS-PORT-REPORT.md`; evidence under
`experiments/glon-doom/evidence/g6d-win/`.

## 10ac. AvP G6d A-3 side-corridor entrance fix (2026-11-15)

The A-3 side entrance at the corridor's north turn (`x=1152..1280`,
`y=384`) was visually blocked by a floating south-wall decoration panel.
`gl_corridor_static()` drew its south-wall backing boxes, service quads and
`GT_ART_PANEL` vent quads from `x=780..1260` at `y≈374..383`, without stopping
at the side opening. Panels at `x=1100` and `x=1180` therefore crossed the
opening while the Glon wall/collision remained open; the player walked through
non-collidable decoration. The panel was introduced by G5p (`a3886fc`);
G5o greybox (`98e96ad`) had no such panel. Later material work changed its
appearance, not its extent.

Fix `7121aab` clips/skips only the south-wall decorations (backing, trims,
ribs, service quad, warm strip, pipe and accent boxes) at the side opening;
north-wall panels and all other geometry are unchanged. A new
`--entrance-test` checks the south panel x-spans stay at/left of `x=1152` and
that `(1200,384)` and `(1200,500)` are traversable; it is part of `make test`.
Linux full tests pass, frozen S1 unchanged. The Windows distribution was
rebuilt; native Windows self-test, entrance-test, WASAPI audio-device and
sfx-device tests pass. Before/after evidence:
`experiments/glon-doom/evidence/g6d-entrance/`; report:
`experiments/glon-doom/G6D-A3-ENTRANCE-FIX-REPORT.md`.

## 10ad. AvP G6e first combat loop (2026-11-15)

G6e adds the smallest complete rifle-versus-Alien loop on branch
`glon-avp-g6e`, based on G6d `ab9544e`; G6d is unchanged. Combat rules execute
in `doom.glon` via a seventh `fire` argument to `doom/tick`: ammo spend, 640-unit
range, forward depth, ray-circle aim test, wall/door LOS, 25 damage, two-tick
hit reaction, terminal death state and ammo/health reset. The host only maps
F/left-mouse-down to a fire tick, tints/dims the existing Alien sprite for hit
and death, and plays rifle SFX when the authoritative `Status.ammo` decreases.
The old independent 110 ms host rifle cadence was removed; the rifle is
semi-automatic in this milestone.

Hit state `3` lasts two fixed updates and expires to state `1` if detected,
otherwise `0`. Dead state `4` skips the living Alien update, so it cannot move
or attack until reset. Tests cover hits, aim/range/door misses, damage, both
reaction transitions, death, no-ammo rejection, reset and determinism.
`--combat-test` is in `make test`. The loader was already near capacity, so
host tick-block construction was normalized for cancelled opposite keys and
render blocks are omitted in non-rendering tests; no capacity or frozen S1
semantics changed. Linux full tests pass; native Windows self/combat/WASAPI
tests pass. Report: `experiments/glon-doom/G6E-COMBAT-REPORT.md`; evidence:
`experiments/glon-doom/evidence/g6e/` and `g6e-win/`.

## 10ae. AvP G6f death collapse and corpse (2026-11-15)

G6f, based on G6e `6c608a1`, adds a Glon-owned lifecycle: hit state 3 (four
ticks, red flash/recoil), dying state 4 (18-tick collapse), corpse state 5
(terminal until reset). The host renders the existing Alien sprite rotated
around its ground pivot using a screen-plane billboard roll (OpenGL) or
nearest-neighbour sprite rotation (CPU); it does not choose the state. The
corpse has a small circular collision footprint (`radius2 144` plus player
radius) and cannot move, attack or be damaged. Reset restores state 0, health
100 and ammo 24. `--combat-test` verifies phase timing, persistence, collision,
center/offset clearance, no corpse damage and reset; existing G6e regressions
remain in `make test`. Linux full tests and native Windows self/combat/WASAPI
tests pass. The collapse is a rigid billboard tip, not a convincing articulated
death; rendered frames were inspected on Linux and Windows GL. Report:
`experiments/glon-doom/G6F-DEATH-COLLAPSE-REPORT.md`.

## 10af. AvP G6f.1 corpse stability and rifle feedback (2026-11-15)

G6f.1, based on G6f `42d4156`, fixes apparent corpse movement. Simulation
coordinates, collision centre and door state were already invariant; the
visual defect came from state 5 falling through `alien_frame_select()`'s living
direction logic and from a camera-facing billboard rolled around camera-right.
State 5 now uses the idle frame. The final corpse is drawn as low fixed
world-axis planes in GL (centered flattened sprite on CPU), with no
camera-facing rotation; dying state 4 uses centered shrinking geometry. The
corpse collision centre remains the death position with radius² 144. A
600-frame stationary test checks state/phase/coordinates and corpse-region pixel
hashes. Accepted shots now use the existing ammo-decrease event to start an
80 ms GL muzzle flash and small recoil; empty shots do not flash. The metallic
contact sound was traced to generic collision audio: at the reproduced point
near the crate it is `cargo_impact.wav`; away from cargo it is `wall_thud.wav`,
not gunfire or the door. It was left unchanged. Linux full tests and native
Windows self/combat/stability/WASAPI tests pass. Report:
`experiments/glon-doom/G6F1-CORPSE-STABILITY-REPORT.md`.

## 10ag. AvP G6f.2 door visibility and audio sync (2026-11-15)

G6f.2, based on G6f.1 `72769fc`, fixes premature corridor disappearance and
delayed closing sound. Simulation door state was continuous, but the CPU
`render-column-block` used the binary `door_blocked` threshold to replace the
whole doorway with a closed-door column at open<32. It now uses the physical
aperture `(320-door_open, 320+door_open)` and keeps the corridor visible until
the leaves meet. GL already used geometric leaves. The closing audio event was
already at transition start; the existing asset's impact onset is ~680ms while
the door closes in 267ms, so close playback starts at a measured 410ms offset,
placing the impact at ~270ms. Opening starts at 0. Events fire once and repeat
suppression is tested. The unused runtime `doom/lines` legacy table was removed
to restore loader headroom (free302); level geometry is hard-coded and unchanged.
Linux full tests and native Windows door-sync/combat/corpse/audio tests pass.
Report: `experiments/glon-doom/G6F2-DOOR-SYNC-REPORT.md`.

## 10ah. AvP G6j.3 cocoon animation acceptance (2026-11-17)

G6j.3, branch `glon-avp-g6j3-cocoon-experiment`, based on the G6j.2 line,
corrects the cocoon opening's disappearing half-shell. Root causes were
cropped `pulse2`/`pulse3` source frames (right side missing), compressed
`hatch1`/`hatch3` frames, and a floor anchor that held the sprite roots 7.68
game units above the floor. The correction rebuilds the pulse silhouettes,
restores the compressed hatching frames around the fixed root base, and changes
the cocoon anchor to -0.01 (about 0.64 game units above the floor). Art,
generated header and correction are in commits `81c28ad` and `728c0b5`.
`--cocoon-test`, `--self-test`, the frozen S1 check and the generated-header
check pass. The user inspected the native Windows build and accepted the
principal fix. A slightly disconnected foot appearance remains, accepted as a
cosmetic limitation and explicitly deferred. This is a development milestone,
not a release: G6j.2 and all earlier builds are untouched, and no merge, push,
tag or publication occurred. Report:
`experiments/glon-doom/G6J3-COCOON-ANIMATION-ACCEPTANCE-REPORT.md`.

## 10ai. AvP G6k north corridor composition (2026-11-17)

G6k, branch `glon-avp-g6k-corridor` from accepted G6j.3 `18d204a`, completes
the previously unpainted long north corridor (`x=768..1152, y=384..1024`).
That area had level geometry, collision, floor and ceiling but no wall skins,
lighting or trim, leaving black voids beside the painted east A-3 corridor.
The implementation adds a visual-only `gl_north_corridor()` composition using
the existing corridor steel/panel/floor textures, ceiling panel, room wall-bay
and fixture helpers, conduit primitives and warm guide strips. It adds no
bitmap assets, geometry, collision, door, enemy, cocoon, weapon or gameplay
change. Focused tests, cocoon regression, geometry/collision checks, the frozen
S1 guard and the generated-header check pass; the east corridor is
pixel-identical. The full `make test` attempt did not complete within the tool
timeout while in an unrelated long IDM test. The first Windows inspection accepted floor/ceiling but rejected the walls:
additive `eng_wall_bay_x` boxes made repetitive flat grey slabs and dark lower
wedges. Correction `2d4967a` removed the additive boxes but still only overlaid
art 0.12–0.30 units in front of the base walls; native Windows still showed the
blue-grey `GT_SERVICE`/`GT_PANEL` base surfaces (white fastener squares and
yellow rectangles), and the narrow `GT_ART_WALL` crop used for the overlay was
plain seam steel, not panel art. The second rejection established that the
visible layer was the base wall, not the overlay. Correction `637aa1f` paints
the north corridor base boundary walls themselves with the full `GT_ART_PANEL`
texture (`u=length/80`), adds the previously missing west span, removes the
redundant overlay skins/panels, and leaves the east corridor pixel-identical.
A third native inspection showed only the left wall corrected. The actual
corridor is the x=1152..1280 space: left x=1152 matched the old side test, but
right x=1280 and far y=1024 still used the shared `GT_SERVICE` base wall. Fix
`486f855` splits the shared x=1280 base wall at y=384 (preserving the accepted
east-corridor segment), classifies the north right wall and far wall, and adds
actual-corridor diagnostic views. Focused tests, frozen-S1/header checks pass.
The corrected Windows SHA-256 was `69ecc279...`; the user accepted the corridor
after native Windows inspection, and G6L starts from `d2a2248`. Report:
`experiments/glon-doom/G6K-NORTH-CORRIDOR-REPORT.md`.

## 10aj. AvP G6L space-station repair (2026-11-17)

G6L, branch `glon-avp-g6l-station` from accepted G6k `d2a2248`, was first built
as `f6e0766`/`d1bd51e` with two 192-wide rooms, an x=960 partition and 128-wide
openings. Native review rejected it as a cramped maze with paper-thin walls,
unconvincing procedural windows and an unexplorable route. The old
`g6l-station-test` passed because it called `doom/check-all` at isolated points,
bypassing normal `doom/move-x/y`, object collision, door sequencing and a
contiguous spawn route. A real movement test stops at x≈1016 against a
foreground object/cocoon until transient actors are cleared.

Repair `5126047` removes the partition maze and uses two large rooms: the south
observation room `x=128..768, y=640..1024` and west machine hall
`x=768..1152, y=384..1024`, linked by three 160-wide framed portals at
`y=640 x=560..720`, `x=768 y=704..864` and `x=1152 y=704..864`. The loop is
engineering room -> east corridor -> north corridor -> west hall -> south room
-> engineering room. Thick portal jambs, corner columns, base trim, ceiling
beams, window reveals and mullions replace the thin-partition look. The supplied
space.zip source art is under `assets/space/source`; converted raw textures are
`planet.rgb`, `space-wide.rgb` and `space-dust.rgb` (the last blends nebula and
deep-field). Three recessed windows use planet, wide-scene and dust
compositions; walls at x=128/y=1024 remain solid and collidable. No S1/ABI,
geometry vertex/linedef, door, entity, weapon, AI or memory-layout changes.
`--g6l-station-test` now has 10 collision probes; new
`--g6l-traversal-test` walks the full loop using normal movement/collision and
returns to the original room. Self, collision, entrance, gameplay, cocoon,
stationary, multi-alien, combat, space-asset, frozen-S1 and generated-header
checks pass. Full `make test` was not run to completion. Windows exe SHA-256
`4fb6c79e...`; native visual/gameplay acceptance remains pending. Report:
`experiments/glon-doom/G6L-STATION-REPORT.md`.

## 10ak. AvP G6M forward-section construction kit (2026-11-17)

G6M, branch `glon-avp-g6m-forward` from the G6L repair `cee126a`, extends the
vessel forward with a central access corridor and five functional spaces:
bridge/flight deck, communications, crew quarters, medical bay and engineering
control. Orientation is `+X` bow, `+Y` starboard; the spawn still faces +X.
World bounds expand to `x=128..2784, y=-192..1024`. The accepted G6k/G6L
engineering room, east/starboard corridors, observation room, machine hall,
door, cocoon alien behaviour and observation windows are retained. The old
east-corridor end is now a 128-wide throat into the 192-wide central access
corridor; the G6L traversal test was adjusted to turn before the new opening.

The implementation is a reusable construction kit, not five bespoke rooms:
`g6m_room_shell`, `g6m_corridor`, `gl_portal_x/y`,
`gl_observation_window_x/y`, `g6m_screen_x/y`, `g6m_console_x/y`,
`g6m_ceiling_light`, `g6m_bunk`, `g6m_locker`, `g6m_med_bed` and
`g6m_med_cabinet`. Standard clear room span is 384×416, central corridor
864×192, portal 160×116 and window glazing z=32..112. Recipes and deck rules
are in `experiments/glon-doom/G6M-CONSTRUCTION-RECIPES.md`.

Renderer, collision and LOS stay consistent: 20 new segments in `gl_walls[]`
(materials 4/5), `doom/check-forward` and `doom/los-forward`.
`tests/check_g6m_layout.py` asserts all three tables are identical and all six
new portals remain open. The evaluator's 512-form block limit, not loader
cells, forced the forward tables into separate functions; the top-level scalar
setup was wrapped in a `do [ ... ]` to free form slots. Loader after game load
is 20,831/25,000 (4,169 free); after host blocks 22,146/25,000 (2,854 free).

`make test` passed on the final Linux build, including new
`--g6m-station-test`, `--g6m-traversal-test`, the retained G6L tests, the full
gameplay/audio suite and the frozen-S1 check. The traversal test starts at the
original spawn, reaches the central spine and bridge, visits every new room and
returns to `(320,320)` using normal movement/collision. 28 Linux
OpenGL/D3D12 captures at 960×600 were inspected against the supplied concept
references; evidence and the final deck plan are under
`experiments/glon-doom/evidence/g6m/`. Windows cross-build:
`dist/g6m/windows/doom.exe`, 8,275,968 bytes, SHA-256 `eb1039bd...`. Native
Windows visual/gameplay acceptance remains pending; no push, merge, tag or
release. Report: `experiments/glon-doom/G6M-FORWARD-SECTION-REPORT.md`.

## 10al. AvP G6N automatic blast doors and signage (2026-11-18)

G6N, on the uncommitted G6M branch `glon-avp-g6m-forward`, installs **seven**
automatic blast doors using one shared component: ENGINEERING, MAIN ACCESS,
BRIDGE, COMMS, CREW QUARTERS, MED BAY and ENGINEERING CONTROL. The old x=768
manual blast door is retained through `door-open`/`door-target` compatibility
aliases and gains the automatic proximity trigger. All doors share the same
frame/leaf renderer, leaf-span collision and LOS, target/open/timer controller,
status indicator and open/close SFX.

Door configuration is canonical in `doom-host.c` and injected into Glon as one
flat block plus a mutable state block. The controller is
`g6n-auto.glon`, loaded only when automatic doors are enabled; legacy headless
tests keep the old manual path. Collision and LOS use the two actual leaf spans
(`start..mid-travel`, `mid+travel..end`), so the visible gap and passable gap
change together. Player and living main-Alien proximity trigger doors;
scuttlers do not trigger them. A per-hatchling confinement flag, set by cocoon
hatching, keeps newly hatched scuttlers in engineering without breaking the
existing AI test scenes.

The mirrored G6M wall lettering was fixed at the wall orientation layer: G6M
wall skins draw both faces with depth-selected U order, and door signs use a
four-direction screen-right axis helper. The bridge north and south A-3 wall
captures are readable. `--g6n-orientation-test` covers N/S/W/E.

`make test` passed, including new `--g6n-door-test`, `--g6n-orientation-test`,
17 G6N captures, retained G6L/G6M tests, gameplay, audio and frozen-S1. Loader
after game (auto off) is 22,121/25,000 used (2,879 free); after host blocks
23,442/25,000 (1,558 free); auto-on after host blocks 23,702/25,000 (1,298
free). The binding limit was loader table/cumulative test parsing, not the
512-form limit; fixes were flat door config, the optional controller file and
compact test-scene helpers. Windows cross-build:
`dist/g6n/windows/doom.exe`, 8,293,888 bytes, SHA-256 `668c2525...`. Native
Windows visual/gameplay acceptance remains pending; no push, merge, tag or
release. Report: `experiments/glon-doom/G6N-AUTOMATIC-DOORS-REPORT.md`.

## 10am. AvP G6N.1 directional doors and opening audio (2026-11-18)

G6N.1 corrects two native-play issues on the uncommitted G6N work. Side-room
doors now use configurable directional activation zones instead of one circular
radius: `side=±1`, `corridor_depth=72`, `room_depth=420`, `edge=8`. The central
corridor's pass-by lane is outside the 72-unit approach depth, so COMMS,
CREW QUARTERS, MED BAY and ENGINEERING CONTROL no longer open while walking
past. Intentional approach, activation from inside rooms, main-Alien
activation, obstruction protection, reopening and independent state remain.
Axis-0 corridor doors keep their circular approach radius. No ship geometry
moved.

The missing opening hiss was a voice-tag interaction: opening and closing shared
one tag, so the closing sound stopped the still-playing opening sound. G6N.1
gives each event a distinct per-door tag (`100+i` open, `200+i` close) and a
16-voice pool, raises opening gain to 1.35, and emits exactly one event per
state transition via `sfx_auto_door_event`. The door-open asset already loaded
correctly (97,020 frames, 2.2 s). Reversal stops the pending close tag before
opening.

Full `make test` passed, including new `--g6n-audio-test` and the expanded
`--g6n-door-test` pass-by/approach/entry-exit/Alien cases. Loader: auto off
after game 22,121/25,000 used (2,879 free), after host blocks 23,442/25,000
(1,558 free); auto on after host blocks 23,974/25,000 (1,026 free). Windows
cross-build: `dist/g6n1/windows/doom.exe`, 8,303,616 bytes, SHA-256
`6e60d282...`; launcher `run-g6n1.bat`. Native Windows acceptance remains
pending; no push, merge, tag or release. Report:
`experiments/glon-doom/G6N1-DOOR-PROXIMITY-AUDIO-REPORT.md`.

## 6pm. GCS-11 industrial materials and lighting (2026-11-19)

The accepted industrial cargo bay was playtested and still read as a flat,
sparsely furnished warehouse. The approved follow-up raises OpenKTG from eight
to eleven display graphs (2,097,152 -> 2,883,584 B) and reuses three GCS-7
recipes verbatim: `bulkhead-recessed`, `floor-industrial` and `steel-brushed`.
No normal graphs are loaded. Palette 3 now selects bulkhead walls/ceiling,
detailed deck floor and brushed metal trim; the old 8-graph mapping remains for
comparison.

A bounded cargo lighting experiment uses four Glon-placed type-15 fixtures as
actual point lights, a 12x12 floor lighting grid, 17 ray/AABB occluders,
ambient 0.32/0.34/0.38 and specular 0.16. Clean rooms/corridors keep the accepted
path. Four-state evidence is in
`experiments/glon-gcs11-materials/evidence/industrial-lighting/`; Windows
evidence and the packaged no-argument launcher (429.827 ms) are under
`evidence/windows-industrial-materials-lighting/` and
`dist/windows/run-gcs11.bat`.

Tests: frozen S1 PASS; arch/object hashes unchanged; object audit 0; grid
100-room ALL PASS; GCS-7 library PASS; scene/OKTG PASS; Windows arch/object/
OKTG/grid PASS. Combined 600-frame: Linux 64.1/62.5 FPS, Windows 143.8/140.3
FPS; 1,791 boxes, 21,944 triangles. No PBR/deferred renderer, probe system,
mesh caching, audio, Phase C, enemies, combat or Android. No push/merge/tag.


## 8am. GCS-12 Phase B1 imported QUOD resources (2026-11-20, `ab7998b`)

QUOD licensing was corrected to verified CC0 1.0. Phase B1 added a generic
path-keyed image-texture provider and Glon palette assignment, incorporated ten
selected QUOD textures into the existing cargo bay, produced controlled A/B/C
and simplified-geometry comparisons, and built a self-contained Windows bay
demonstration. C improves walls/floor/containers/racks but is not QUOD parity;
floor aspect, wall tiling, control/indicator usage, dark machinery, gamma/tint
and lack of normal/emissive maps remain. No substantial OpenKTG extension or
Phase B2 texture was implemented. Automated checks pass; physical Windows
visual assessment pending. See `GLON-ARCHITECTURE-MEMORY.md` section 28.

## 7pm. GCS-12 Phase A functional surfaces (2026-11-19, `48c0676`)

Started a separate `glon-gcs12-functional-textures` worktree from GCS-11
`d17d655`. Analysed the owner-supplied QUOD archive (88 PNGs; mostly small
64/128 textures plus non-square strips, panels, signs and alpha cut-outs) without
committing or packaging any QUOD asset. Wrote `QUOD-REFERENCE-ANALYSIS.md` and
`OPENKTG-CAPABILITY-AUDIT.md`.

Added a bounded OpenKTG adapter resolution extension (32/64/128/256 square),
then eight original functional surface prototypes: reinforced bulkhead,
machinery face, equipment rack, control panel, cargo container, maintenance
hatch, vent shutter and indicator panel. Sizes 3×256, 2×128, 3×64; 8,899 B
recipe text; retained 966,656 B, 33.5% of the GCS-11 2,883,584 B baseline.
Resolution experiment (bulkhead/control at four sizes) is 696,320 B.

Built a Windows texture demo (`dist/windows/run-gcs12.bat`) showing generated
previews on simple cubes; no-argument launcher verified and Windows-rendered
grid/close-up captured. Linux/Windows `--oktg-test` pass and repeat identically
within platform; cross-platform hashes differ. GCS-11 arch/object hashes, object
audit, grid 100-room, GCS-7 library and frozen S1 pass.

Stopped before Phase B geometry-versus-texture object comparisons. No push,
merge, tag or deployment; physical Windows assessment pending.
## 9am. GCS-12 final rendering correction (2026-11-20, `4f30aba`)

Accepted B1 after manual Windows playtest and corrected its rendering without
changing architecture, collision, frozen S1 or the memory map. Added generic
independent UV axes/crop/tint, aspect-correct floor, low-repeat cropped wall,
darker trim, control/indicator/light-strip use and bounded unshaded emissive
surfaces. Emissive is appearance only; it does not illuminate. Clean rooms are
pixel-identical to B1. C is 11 QUOD PNG / 96,237 disk B / 426,760 decoded B /
3,310,344 total texture B; final bench 20.480 ms/48.8 FPS vs B 21.142 ms/47.3
FPS (host noise). Windows no-arg launcher final 341.433 ms (observed 341–597 ms across runs); actual corrected
Windows frames captured. Phase B2 deferred; lighting-probe proposal not
implemented and awaiting approval. See `GLON-ARCHITECTURE-MEMORY.md` section 29.

## 10am. GVA playable encounter (2026-11-20, `gva-playable-encounter`)

Branched a separate gameplay worktree from accepted GCS-12 `475612a`; GCS-12
remains accepted, GCS-13 is parked. Recovered the accepted G6f.2/AvP pulse rifle,
alien idle/walk/attack frames, CC0 audio and Glon hitscan/damage vocabulary,
then ported the gameplay vocabulary into the GCS-12 raylib host because the AVP
SDL/span renderer and map were incompatible. Added a 182-line Glon gameplay
program owning health, ammo, fire/damage, alien states (idle/patrol/pursuit/
attack/hit/death), result, restart and one bridge door/switch. Native host
provides collision, room-graph next-portal queries, ray/LOS, movement, sprites,
audio and HUD. Four rifle hits win; alien attacks can kill; R restarts.
Automated Linux and packaged Windows tests pass; actual Windows no-argument
launcher and cargo/winning frames captured. 84 objects/19 types, 1,797 boxes,
22,016 triangles preserved; Linux 33.6 FPS vs native Windows 57.3 FPS, startup
739.018 ms warm / 970.603 ms latest (observed 657-1,176 ms) Windows. Physical gameplay acceptance pending. No push/merge/tag.

## 12pm. GVA-2 experimental scuttlers, cocoons and ambient music (2026-11-21)

- Branch `gva-scuttlers-cocoons` from accepted GVA `572c52e` preserves the
  single-alien baseline. Recovered AVP G6h scuttler frames/tuning (health 50,
  speed 4 AVP units/tick, 0.75 m lunge, visual/timing attack, dead frame) and
  G6j/G6j.3 cocoon artwork/lifecycle (480+48 ticks, health 2, destructible,
  spawn). No scuttler-specific sound asset existed; no replacement invented.
- One shared Glon actor table has five slots (adult, two active scuttlers, two
  reserve actors) with per-actor health/state/awareness/timers/active; two
  cocoon records are Glon-owned. Host supplies positions/headings, 3D LOS,
  room-graph pathing, collision, rendering, multi-contact scanner projection and
  streamed audio. Two cargo cocoons hatch reserve actors; all actors use the
  same perception, navigation, hitscan and scanner vocabulary.
- Scanner draws every living contact within 10.94 m with AVP styling, no LOS
  filter and independent side/depth; dead contacts disappear. Hitscan selects
  the nearest forward actor/cocoon AABB and damages only it. Victory requires all
  hostile actors; objective no longer depends on room entry; restart restores
  all actors/cocoons.
- Streamed recovered AVP ambience (`ambient_loop.wav`, CC BY 4.0) with looping,
  mixing, Glon music policy, no overlapping restart stream and exit cleanup.
- Verification: Linux/Windows `--gva-test`, `--gva-multi-test`, `--gva-e2e`,
  `--gva-music-test`, architecture/object/material/grid/frozen-S1 PASS.
  Measured Linux 41.590 ms/24.0 FPS, tick 4,074,077 ns; Windows 20.418 ms/
  49.0 FPS (90-frame bench); loader 51,844; heap 35,168; Glon 506 lines/
  17,204 B; host 9,558 lines; package 56,732,079 B. Physical acceptance pending;
  no push/merge/tag/deploy.
- Movement correction: adult death keeps result 0, scuttlers alive and WASD
  available. The freeze was an overlapping-live-collider trap; movement now
  permits escaping an existing overlap. Dormant/alerted/hatching cocoons block
  victory; destroyed cocoons or dead hatched actors resolve them.
- Restored exact AVP runtime soundtrack (`ambient_loop.wav` SHA-256
  `679a6011...`, source `1280420e...`), Tommaso Motteran/Freesound 873687/CC BY
  4.0. AVP gain 3.0 at 60% (~1.08) was lost as 0.30; raylib now 1.80 with M/N
  diagnostics and `--gva-music-test`. Original AVP credits restored verbatim
  plus verified asset attribution; C opens credits.

## 12pm.3 GK-0 Game Kit vocabulary (2026-11-21)

Experimental `glon-game-kit-gk0` worktree from GVA-2 `f134b45`. Added the first
reusable Game Kit vocabulary and GK-1 demonstration: one configurable action map
(SPACE/LMB fire, WASD, arrow turn/look, E/R/C/M/F3/Esc; F retired), data-defined health pack
(25 cap100), ammo pickup (12 cap48), medical station (30 repeatable cap100),
inventory counts, one-shot item consumption and restart restoration. Items use
one generic interaction/render/status path; no new native item subsystem or art.
Glon owns amounts/consumption/counts; host owns spatial/render/input/audio.
Docs: `GLON-GAME-KIT.md`, capability matrix, examples and natural-language
authoring record. Linux 27.0 ms/37.1 FPS, tick 2.96 ms; Windows 19.2 ms/52.1
FPS; loader 52,420; heap 35,168; package 70.2 MB/245 files. Physical acceptance pending.
No push/merge/tag/deploy; stop before multiple weapons/vertical navigation.

## 12pm.4 GK-1 cocoon feedback and adult death (2026-11-22)

Cocoon ray/AABB/Glon damage tests passed at close/medium/oblique; the physical
symptom was missing first-hit feedback plus F3 damage resetting to 0. Added
health tint, a brief flash, target/cocoon health and persistent last-hit F3
diagnostics without changing AABB or damage. Adult state 4 previously reused the
idle frame at 0.8 scale, producing a miniature upright alien; it now uses a
reusable low-poly fallen-actor model (segmented torso/ribs, elongated skull,
dorsal tubes, tail, splayed limbs) lying on the floor, stays non-blocking and
leaves the scanner. Credits now use readable bundled DejaVu Sans at larger
sizes with a near-opaque scrolling panel. Arrow keys turn/look continuously via
the action map, with configurable rates and mouse-delta suppression while held.

## 12pm.5 Game Kit final checkpoint and suspension (2026-11-22)

Game development is suspended. The preserved feature HEAD is `76e5481`
(`fix: improve corpse credits and keyboard aiming`) on `glon-game-kit-gk0`;
the full preservation record is `GAME-KIT-CHECKPOINT.md`. The GVA-2 baseline
`glon-gva-playable-encounter`/`gva-scuttlers-cocoons` at `f134b45` is untouched.
Latest verified: Linux 26.966 ms/37.1 FPS, tick 2,956,881 ns; Windows 19.190
ms/52.1 FPS, tick 3,000,352 ns; package 70,228,363 B/245 files. Automated
Linux/Windows GVA/multi/e2e, audio/click, architecture/object/material/grid/ray
and frozen-S1 checks passed. Outstanding: physical acceptance of the low-poly
corpse, DejaVu-Sans scrolling credits and arrow-key turn/look. No push, merge,
tag, release or deployment; no new milestone until explicit resumption.

## 12pm.2 GVA-2 clicking-sound correction (2026-11-21)

Audio trace (`GVA_AUDIO_TRACE=1`, `--gva-click-test`) identified the repetitive
click as `cargo_impact.wav` retriggered every frame: `gva_shot.damage` retained
the last hit unless firing. It was not music, scuttler movement/lunge/attack or
cocoon audio; scuttler hits share impact, not the adult shriek. Fix assigns
damage zero on non-fire frames. Before/after traces show repeated idle impacts
before and none after. No sound asset changed. Linux/Windows gameplay, multi,
e2e, music-test and click-test pass; package rebuilt. Physical acceptance
pending. No push/merge/tag/deploy.

## 11am.4 GVA alien perception and AVP scanner (2026-11-20)

Physical playtest reported detection only after entering the cargo bay.
Investigation found no room-ID check; the old 7 m near test plus LOS had no
facing/FOV, awareness memory, hearing or damage alert. Glon now owns visual
range 18 m, total FOV 120°, hearing 30 m, awareness (unaware/investigate/alerted),
reason (visual/gunfire/damage/lost), state/attack/result. The host uses range,
bearing vs alien heading and the corrected 3D alien-eye-to-player-chest segment;
room membership is not used. Gunfire and damage alert from outside the room and
set last-known position; lost sight triggers room-graph investigation to that
point and returns to patrol on arrival; recovering sight resumes pursuit.
Closed doors/walls/equipment block vision. The alien turns toward its target.

Ported the earlier AVP motion tracker from `doom-host.c` (`tracker_blip`,
`tracker_contacts`, `tracker_contact_xy`, `gl_draw_tracker`) and
`G5M-INVESTIGATION.md`: dark panel, green/amber bar, ring, crosshair, centre
tick, green/red blip, no-contact dot. AVP 700-unit range = 10.94 m
(`scanner-range=1094` cm); all-around living contacts with no LOS filter, as in
AVP; side/depth uses player view; door-blocked bar amber. Glon owns
`scanner-detected`; host positions/renders. Placed above preserved health
because AVP bottom-left would overlap it. No tracker image/audio asset existed;
no new artwork/audio.

F3 adds detection distance, range, FOV, bearing, visibility, LOS, awareness,
reason, scanner contact/range/side/depth. Linux/Windows tests cover open-door
vision, closed-door concealment, outside FOV, gunfire/damage alerts, pursuit
through a doorway, last-known investigation, loss/recovery and scanner
range/direction. Loader 48,980; heap 35,168; Glon 250 lines/8,734 B; host 8,753
lines. Physical acceptance pending. Muzzle/hitscan/HUD/door preserved. No new
artwork, rendering development, Android, architecture or frozen S1. No
push/merge/tag/deploy.

## 11am.3 GVA physical failure: muzzle and doorway damage (2026-11-20)

Third physical Windows test rejected the muzzle flash and reported firing at a
visible alien through an open doorway with ammo decreasing but no damage.
Native weapon inspection found the old anchor `(0.035,0.660)` on the supporting
forearm; the visible barrel opening is `(188,96)` of `768x406`. The full texture
is drawn without crop/flip; the flash now uses that point through the same
scaled/recoiled rectangle. Annotated source and rendered before/after evidence
are in `evidence/muzzle/`.

Damage failure was obstruction: 2D LOS used movement colliders inflated by
`PLAYER_RADIUS` and all objects as full-height, so a player at a doorway/crate
began inside the first sample and every shot was BLOCKED. GVA now casts a 3D
camera-height ray with point walkability, true object AABB heights, and door
leaves only at ray height; open apertures clear. The hit volume is a
`1.30x1.80x1.30` AABB matching the 1.8 m billboard rather than the old sphere
that missed head/feet. Range 60 m and 25 damage are unchanged; muzzle offset is
presentation-only. Added hitmarker, F3/`GVA_DIAG` overlay (health/state/AABB/ray/
intersection/distance/blocker/result/damage/muzzle point) and fixed
`--gva-ray-test` probes. Linux and Windows e2e/test pass the new closed/open-door
LOS, cargo-doorway-edge false-block, and four-shot doorway damage-to-death
regressions without injected hit
events. Physical acceptance pending; side/rear walk-cycle limitation remains.
No new artwork, lighting, texture, Android or architecture work. No
push/merge/tag/deploy.

## 11am.2 GVA physical gameplay corrections (2026-11-20)

Second physical playtest found four remaining defects. Door controls are now
one per approach side, derived from the door and mounted on the jamb inner edge
at chest height (red closed/green open, exact prompts); the four wall-side
panels are removed. Alien side-shuffling recurred because GVA used only four
front/idle/walk/attack frames and a camera-facing billboard, without AVP's
directional heading/frame selection. The host now tracks patrol/pursuit heading,
faces the player in attack and selects front/three-quarter/side/rear/attack
frames from the camera-relative bearing; Glon keeps actor authority. HUD moved
to health bottom-left, large ammo bottom-right with red `00`, centred crosshair,
upper objective and lower prompt. Muzzle flash used the rejected `(0.035,0.660)` anchor in this entry; see
11am.3 for the corrected native `(188,96)` barrel opening. Linux e2e/test and Windows package tests pass;
physical acceptance pending. Directional art has no side/rear walk cycle.

## 11am. GVA door usability correction (2026-11-20)

The first physical playtest found the bridge/laboratory door unusable: the old
GVA switch was a generic plate at bridge `(-5,-2)`, about 7.6 m from the
`(0,-7.75)` door, while the interaction radius was only 2.2 m. It was not beside
the door and no prompt appeared. Replaced it with a reusable interaction record
and four visible quodos control panels mounted at chest height on both wall
sides of the doorway, driven by the same positions used for prompts. Panels
show red closed/green open LEDs, a button, and exact `[E] OPEN/CLOSE DOOR`
prompts; pickup prompt is `[E] PICK UP PULSE RIFLE`. Door animation/collision
and Glon door state are preserved; door open/close audio is reused. Glon owns
objectives and permitted actions. Added `--gva-e2e`, which uses normal movement
and E/fire inputs to complete the full route, player death, restart, victory and
restart on Linux and packaged Windows. Loader stable at 48,516; no frozen-S1,
memory-map, parser/evaluator/GC or GCS-13 changes. Physical acceptance pending.
No push/merge/tag.

