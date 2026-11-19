# GCS-11 — spacecraft materials and object composition

Base: accepted GCS-10 baseline `25b38e2`. Branch: `glon-gcs11-materials`.

**Status: Phase A approved by Windows playtest; Phase B implemented and
stopped for visual assessment.** Phase C (room recipes) is not implemented.
No frozen S1, parser, evaluator, GC or memory-map change.

## Phase A — spacecraft surfaces

The GCS-10 seven-room spaceship geometry is retained. The GCS-11 host replaces
the flat textured room boxes with a clean spacecraft interior:

- off-white, light-grey and cool-grey wall panel fields;
- thin recessed seams between panels (dark backing visible through the gap);
- removable access panels with a metallic border and four fasteners;
- restrained metallic floor, ceiling and portal trim;
- dark non-slip flooring with fine grit and a shallow plate seam;
- integrated ceiling diffusers and luminous strips;
- occasional ventilation grilles;
- full-height room shell split around portals, with portal headers and frames;
- corridor floors, ceilings, side panels and centre lighting.

Placement is deterministic and derived from room ID, palette and existing
architecture; no C room layout is hardcoded. Glon still owns room geometry,
connections, palette and spawn. Surface detail is rendering, not simulation.

Phase B adds objects without changing the approved surface code. Re-running
the Phase A evidence views with `GCS11_OBJECTS=0` produces byte-identical PNGs
to the approved `evidence/phase-a/` set (checked with `cmp`).

## Phase B — reusable spatial objects

Objects are a reusable host catalogue selected and placed by Glon. The host
owns the procedural object definitions; Glon owns composition, placement,
orientation, scale and finish. No room furnishing is hardcoded in C.

### Object vocabulary

`arch/objs` in the `.glon` spec is a list of records:

```text
[ type room x y z rotation scale material flags ]
```

- `type`: `0` console, `1` display screen, `2` chair, `3` desk, `4` bed,
  `5` storage locker, `6` cargo crate, `7` medical table, `8` equipment
  cabinet, `9` machinery unit.
- `room`: room ID from `arch/rooms`.
- `x,y,z`: local placement in millimetres from the room centre; `y` is the
  object base height (stacked crates use `y=750`).
- `rotation`: `0`, `90`, `180` or `270` degrees around Y.
- `scale`: percent of the definition's default dimensions (`50..200`).
- `material`: object finish set (`0` standard, `1` bridge, `2` medical,
  `3` industrial, `4` cargo, `5` science).
- `flags`: bit 0 = no collision, bit 1 = screen power on.

`arch/build-objects` emits this as a separate Glon block; the approved
architecture descriptor v1 is unchanged. The host ingests and validates the
object block independently. See `OBJECT-CATALOGUE.md` for dimensions,
collision extents and material roles.

### Catalogue

All ten types are present and used in the seven-room demonstration (43
instances, all ten types):

| Type | Default W×D×H (m) | Collision half-extents (m) | Reused parts/materials |
|---|---|---|---|
| computer console | 1.30×0.75×1.30 | 0.70×0.44 | body/trim/screen |
| display screen | 1.20×0.10×0.72 | — (no collision) | bezel/screen/bracket |
| chair | 0.62×0.62×1.05 | 0.33×0.33 | pad/trim/pedestal |
| desk | 1.80×0.80×0.76 | 0.92×0.42 | body/trim/drawer |
| bed | 1.05×2.10×0.75 | 0.55×1.08 | frame/pad/blanket |
| storage locker | 0.80×0.55×1.95 | 0.42×0.30 | body/door/vents |
| cargo crate | 0.90×0.70×0.75 | 0.47×0.37 | body/corner frame |
| medical table | 0.90×2.05×0.95 | 0.47×1.05 | pedestal/pad/rails/IV pole |
| equipment cabinet | 1.10×0.55×1.80 | 0.57×0.30 | body/doors/status strip |
| machinery unit | 1.40×0.90×1.70 | 0.72×0.47 | body/pipes/tank/screen |

Definitions are shared static part builders in
`host/glon_raylib_host.c`; every instance reuses the same geometry code and
the existing eight material graphs. No new texture was generated for objects.
Screens are emissive flat geometry with dark UI bars, not baked textures.

### Composition and collision

`specs/spaceship.glon` places 43 objects across the seven rooms: bridge
consoles/chairs/desk/screen, medical table/cabinets, storage lockers/crates,
laboratory desk/console, engineering machines, cargo stacks and crew beds.
`specs/spaceship-alt.glon` uses a different 13-object layout. `spaceship-mixed`
keeps an empty object list for the procedural-annex regression.

Object collision is an axis-aligned 2D boundary from the definition, scaled
and rotated. Wall screens disable collision. Player movement and the
collision/navigation test both use the same object boundaries. Placement keeps
room centres and portal lines clear.

## Material library

`scenes/spacecraft.gcs` defines eight display graphs (exactly the current
2 MiB retained-texture limit). Six are new GCS-11 compositions built only from
primitives already exposed by the frozen OpenKTG adapter; two are reused
verbatim from the accepted GCS-7 catalogue.

| Material | Origin | Hash | Use |
|---|---|---|---|
| panel-offwhite | new | `3ad81d72` | palette 0 / object body |
| panel-lightgrey | new | `52728818` | palette 1 / panel |
| panel-coolgrey | new | `1c589ab4` | palette 2 |
| floor-nonslip | new | `aedb5797` | all floors |
| ceiling-diffuser | new | `1e3a9dc5` | all ceilings |
| trim-metal | new | `dc4ce183` | trim |
| vent-grille | GCS-7 reuse | `a9d4f75e` | vents |
| door-armoured | GCS-7 reuse | `3c6247ca` | doors / crate body |

New recipes use only `flat`, `noise`, `cells`, `transform`, `blend`, `blur`,
`glowrect` and `colourise`. No new OpenKTG operator was invented. The reused
graphs keep their GCS-7 display hashes. `materials/catalogue.json` records
previews, node counts, peak memory and provenance; GCS-7 files are unchanged.
No Phase B material refinement was undertaken.

The material budget is unchanged from GCS-10: 8 graphs × 256×256 RGBA =
2,097,152 bytes retained. Peak intermediate allocation is 2,101,248 bytes
(`floor-nonslip`), within the 8 MiB live and 2 MiB final limits.

## Lighting and materials are separate

Texture generation carries material colour and micro-detail only. No ambient
occlusion, lamp glow or directional illumination is baked into the graphs.
The host applies a deterministic runtime vertex-light model from ceiling
fixtures, plus unshaded emissive diffuser strips and object screens. Replacing
the lights changes illumination without regenerating materials.

## Palette mapping

The existing descriptor palette selects a surface set:

- palette 0: off-white walls, light-grey panels;
- palette 1: light-grey walls, off-white panels;
- palette 2: cool-grey utility walls and panels.

Floor, ceiling, trim, vent and door assignments are shared. Object finish sets
select body/trim/accent roles from the active palette; no per-object texture is
generated. If an older GCS-9/GCS-10 material scene is supplied through
`GCS9_MATERIALS`, the host falls back to the accepted GCS-10 palette mapping.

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
  ./build/glon-gcs11 --arch-shot specs/spaceship.glon evidence/phase-b
```

`--arch-shot` writes Phase A views plus ten object views when objects are
loaded. Set `GCS11_OBJECTS=0` to render the approved Phase A baseline without
objects. The older `--grid`, `--grid-test`, `--grid-bench`, `--scene-test`,
`--oktg-test` and `--oktg-dump` modes remain.

## Windows demonstration

`host/build-windows.sh` cross-builds with Zig/raylib 5.5 and packages
`dist/windows/run-gcs11.bat`. The launcher path was corrected to
`experiments\glon-gcs11-materials\specs\spaceship.glon` and the packaged
launcher was run with no arguments through Windows interop; it loaded the
correct spec, material scene and 43 objects.

Run:

```bat
dist\windows\run-gcs11.bat
```

The packaged exe was also executed through Windows interop for `--arch-test`,
`--object-test`, `--arch-shot`, `--arch-bench` and a default no-argument
launcher start. No physical Windows playtest of Phase B is claimed.

## Measurements

All 1280×720, 600 frames. Phase A values are from the approved build; the
current baseline was re-measured with `GCS11_OBJECTS=0` on the Phase B build.

Linux/WSLg:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Parts |
|---|---:|---:|---:|---:|---:|---:|
| Phase A baseline (no objects) | 13.361 | 19.528 | 74.8 | 1002 | 12024 | 0 |
| Phase B with objects | 15.551 | 22.054 | 64.3 | 1404 | 16848 | 419 |

Windows interop:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Parts |
|---|---:|---:|---:|---:|---:|---:|
| Phase A baseline (no objects) | 2.713–4.204 | 3.599–7.597 | 237.9–368.6 | 1002 | 12024 | 0 |
| Phase B with objects, stationary | 3.676–4.811 | 4.691–6.432 | 207.9–272.0 | 1404 | 16848 | 419 |
| Phase B with objects, traversal | 3.810–4.595 | 4.706–5.993 | 217.6–262.4 | 1404 | 16848 | 419 |

Windows interop timing is noisy across runs; the ranges cover repeated
600-frame runs of the final packaged binary. The median with-object
stationary result was about 4.1 ms / 244 FPS; the object rendering increment
was about 0.6–1.3 ms.

Object construction and memory:

- 10 reusable definitions, 43 instances, all 10 types used; 419 parts per
  frame (9.7 parts/instance average); 1,720 B host object records.
- Glon object-block build: 7.0–12.4 ms; host ingest: 0.001–0.002 ms.
- Host arrays total 2,528 B with objects vs 808 B without; loader 45,811 vs
  45,795; heap 34,768 vs 34,304; GC 2 vs 1.
- Retained textures remain 2,097,152 B; no new material graphs.
- Windows object rendering adds about 0.6–1.3 ms and 402 boxes / 4,824
  triangles over the current surface baseline; Linux/WSLg adds about 2.2 ms and
  is software-rendering-bound.

Spaceship startup (Windows, final build): build 3.7–6.8 ms; ingest
0.007–0.020 ms; geometry 0.005–0.029 ms; material 65–108 ms; object build
6.8–11.6 ms; object ingest 0.001–0.002 ms; total startup 331–502 ms.
Linux/WSLg startup was 530–574 ms.

## Verification

- `ARCH_TEST` spaceship hash `db807714427f60a9`, alt `d7ee669ae9c59759`,
  mixed `082fa02e0c2d1bb3`, all repeated identically and PASS collision/nav.
- Object block hash `969002eb66d1a36b` (spaceship) and `52a8e15fcab6a7eb`
  (alternate), repeat-identical. `--object-test` rejects malformed id, type,
  room, position, rotation, scale, material and flags.
- Each room/portal centre is clear of object collision; the walk route passes.
- Grid 100-room regression PASS (100 rooms / 180 connections / 100 components).
- `--scene-test` and 8-graph OpenKTG determinism PASS; repeat hashes identical.
- Frozen S1 check PASS (`f90496c2...`).
- Packaged Windows launcher path corrected to
  `experiments\glon-gcs11-materials\specs\spaceship.glon`; the no-argument
  launcher was run through Windows interop and loaded 43 objects. Windows
  `--arch-test` and `--object-test` PASS; 600-frame stationary/traversal
  benchmarks completed.
- Phase A surface preservation: `GCS11_OBJECTS=0` evidence is byte-identical to
  the approved `evidence/phase-a/` PNGs.
- Evidence: `evidence/phase-b/` (Linux views), `evidence/phase-b-*.txt`,
  `evidence/phase-b-*.log`, `evidence/windows-phase-b/` (cropped Windows views),
  `evidence/phase-b-preservation.txt`, `evidence/win-launcher-phase-b.txt`,
  `evidence/win-phase-b-*.log`.

## Limits and next milestone

- Uniform per-instance scale only; no independent width/depth/height overrides
  or non-uniform scaling.
- Rotation is limited to 0/90/180/270 degrees.
- Objects are procedural parts; no imported mesh model was needed or added.
- Collision is a 2D axis-aligned boundary; no per-part collision or vertical
  stacking collision. Stacked crates share the lower crate's footprint.
- No PBR/normal-mapped shading; runtime vertex shading plus emissive screens.
- Phase C room recipes are not implemented. No editor, Android work, combat,
  further material refinement, push, merge, tag or deployment.

Phase C should compose these definitions into reusable bridge, medical,
laboratory, crew, engineering, storage and cargo furnishing recipes while
keeping explicit placement available.
