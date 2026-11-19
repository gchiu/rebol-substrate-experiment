# GCS-11 — spacecraft materials and object composition

Base: accepted GCS-10 baseline `25b38e2`. Branch: `glon-gcs11-materials`.

**Status: Phase A only.** Phase B (reusable objects) and Phase C (room
recipes) are not implemented. This milestone stops for visual assessment.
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

## Material library

`scenes/spacecraft.gcs` defines eight display graphs (exactly the current
2 MiB retained-texture limit). Six are new GCS-11 compositions built only from
primitives already exposed by the frozen OpenKTG adapter; two are reused
verbatim from the accepted GCS-7 catalogue.

| Material | Origin | Hash | Use |
|---|---|---|---|
| panel-offwhite | new | `3ad81d72` | palettes 0 |
| panel-lightgrey | new | `52728818` | palette 1 / panel |
| panel-coolgrey | new | `1c589ab4` | palette 2 |
| floor-nonslip | new | `aedb5797` | all floors |
| ceiling-diffuser | new | `1e3a9dc5` | all ceilings |
| trim-metal | new | `dc4ce183` | trim |
| vent-grille | GCS-7 reuse | `a9d4f75e` | vents |
| door-armoured | GCS-7 reuse | `3c6247ca` | future doors |

New recipes use only `flat`, `noise`, `cells`, `transform`, `blend`, `blur`,
`glowrect` and `colourise`. No new OpenKTG operator was invented. The reused
graphs keep their GCS-7 display hashes. `materials/catalogue.json` records
previews, node counts, peak memory and provenance; GCS-7 files are unchanged.

The material budget is unchanged from GCS-10: 8 graphs × 256×256 RGBA =
2,097,152 bytes retained. Peak intermediate allocation is 2,101,248 bytes
(`floor-nonslip`), within the 8 MiB live and 2 MiB final limits.

## Lighting and materials are separate

Texture generation carries material colour and micro-detail only. No ambient
occlusion, lamp glow or directional illumination is baked into the graphs.
The host applies a deterministic runtime vertex-light model from ceiling
fixtures, plus unshaded emissive diffuser strips. Replacing the lights changes
illumination without regenerating materials.

## Palette mapping

The existing descriptor palette selects a surface set:

- palette 0: off-white walls, light-grey panels;
- palette 1: light-grey walls, off-white panels;
- palette 2: cool-grey utility walls and panels.

Floor, ceiling, trim, vent and door assignments are shared. If an older
GCS-9/GCS-10 material scene is supplied through `GCS9_MATERIALS`, the host
falls back to the accepted GCS-10 palette mapping.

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
  ./build/glon-gcs11 --arch-bench specs/spaceship.glon 600 0
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs11-materials \
  ./build/glon-gcs11 --arch-shot specs/spaceship.glon evidence/phase-a
```

`--arch-shot` writes the ten deterministic Phase A evidence views. The older
`--grid`, `--grid-test`, `--grid-bench`, `--scene-test`, `--oktg-test` and
`--oktg-dump` modes remain.

## Windows demonstration

`host/build-windows.sh` cross-builds with Zig/raylib 5.5 and packages
`dist/windows/run-gcs11.bat`. It starts the same seven-room spec and the
GCS-11 spacecraft material scene. No C rebuild is needed to edit the spec or
the scene.

Run:

```bat
dist\windows\run-gcs11.bat
```

The packaged exe was executed through Windows interop for `--arch-test`,
`--arch-shot` and 600-frame stationary/traversal benchmarks. No physical
Windows playtest is claimed.

## Measurements

Linux/WSLg, 1280×720, 600 frames:

| Mode | Avg ms | p95 ms | FPS | Boxes | Triangles |
|---|---:|---:|---:|---:|---:|
| stationary | 9.130 | 10.898 | 109.5 | 1002 | 12024 |
| traversal | 9.515 | 11.404 | 105.1 | 1002 | 12024 |

Windows interop, 1280×720, 600 frames:

| Mode | Avg ms | p95 ms | FPS | Boxes | Triangles |
|---|---:|---:|---:|---:|---:|
| stationary | 2.241 | 2.623 | 446.1 | 1002 | 12024 |
| traversal | 2.081 | 2.724 | 480.5 | 1002 | 12024 |

Spaceship startup: build 4.0–5.8 ms; ingest 0.002–0.011 ms; geometry
0.001–0.003 ms; material 68–86 ms; total startup 320–556 ms. Host arrays
800 B; retained textures 2,097,152 B; loader 44,787; heap 34,208; GC 1.

Compared with GCS-10, box submissions rise from 78 to 1,002 and triangles
from 936 to 12,024 because walls are now constructed from real panel, trim,
access and vent geometry. Windows frame time remains far below the GCS-10
limited-hardware concern; Linux/WSLg is software-rendering-bound.

## Verification

- `ARCH_TEST` spaceship hash `db807714427f60a9`, alt `d7ee669ae9c59759`,
  mixed `082fa02e0c2d1bb3`, all repeated identically and PASS collision/nav.
- Grid 100-room regression PASS (100 rooms / 180 connections / 100 components).
- `--scene-test` and 8-graph OpenKTG determinism PASS; repeat hashes identical.
- Frozen S1 check PASS (`f90496c2...`).
- Evidence: `evidence/phase-a/` (Linux views), `evidence/*.log`,
  `evidence/oktg-test.txt`, `evidence/windows-phase-a/` (cropped Windows views).

## Limits and next milestone

- Phase A is visual surface work; there are still no furnishings, beds, desks,
  lockers, consoles or cargo objects in the world.
- Rooms remain axis-aligned rectangles; portals are framing changes, not new
  navigation semantics.
- No normal-mapped PBR shader; lighting is deterministic vertex shading plus
  emissive geometry.
- Access-panel and vent placement is deterministic from room ID and palette,
  not an editable per-room surface record. A future descriptor extension could
  expose it explicitly.
- No editor, Android work, combat, push, merge, tag or deployment.

Phase B should add a Glon-owned object catalogue and placement vocabulary on
top of this surface baseline, reusing these materials and raylib model loading.
