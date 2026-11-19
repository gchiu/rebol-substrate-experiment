# GCS-10 — user-defined architecture

Base: accepted GCS-9 Phase B baseline `d168312`.
Implementation: `4d7fb5b`. GCS-7 and GCS-9 baselines are
unchanged. No frozen S1, parser, evaluator, GC or memory-map changes.

## Phase A — architectural vocabulary

`arch.glon` is loadable Glon loaded after `world.glon`. It emits the same generic
descriptor as the grid recipe from explicit architectural data:

```text
arch/rooms: [ [ name purpose x z width depth height palette ] ... ]
arch/conns: [ [ room_a room_b wall_a wall_b width kind ] ... ]
arch/comps: [ [ id type room x y z rotation width init ] ... ]
arch/spawn: [ room x y z yaw ]
```

`arch/build-spec` writes the descriptor; `arch/build-current` is the host entry
point. A user edits these Glon data/source blocks and reloads; the C host is not
rebuilt.

### Descriptor limitation found

The existing generic descriptor carries numeric room IDs, geometry, palette and
component records. It has **no room-name or purpose string table**. Names and
purpose codes therefore remain in the Glon specification for authoring and
validation; the host does not display them. The geometry/connection descriptor is
otherwise sufficient for the irregular building below.

### Grid and explicit mix

`world/build-grid` remains available as one recipe. `arch/build-mixed` combines
explicit rooms with a procedurally generated grid annex, joined by one explicit
portal. `specs/spaceship-mixed.glon` demonstrates this (11 rooms, 11 connections,
11 component records).

## Phase B — seven-room spaceship section

`specs/spaceship.glon` defines:

| ID | Name | Purpose | Dimensions mm | Centre x,z | Palette |
|---:|---|---|---|---:|---:|
| 0 | bridge | command | 14000×9000×4500 | 0, 0 | 0 |
| 1 | medical | medical bay | 10000×8000×4200 | -16000, 0 | 0 |
| 2 | storage | storage | 8000×8000×3600 | -28000, 0 | 2 |
| 3 | laboratory | laboratory | 10000×8000×4200 | 0, -15000 | 1 |
| 4 | engineering | engineering | 10000×10000×4000 | -14000, -15000 | 2 |
| 5 | cargo | cargo hold | 10000×10000×5000 | 14000, -15000 | 2 |
| 6 | crew | crew quarters | 10000×10000×3800 | 16000, 0 | 1 |

Connections are bridge–medical, bridge–crew, bridge–laboratory,
medical–storage, laboratory–engineering and laboratory–cargo. All use open
portals in Phase B; corridors are host-derived rectangles. The layout is a tree
with an irregular branch, not a grid.

`specs/spaceship-alt.glon` changes dimensions, positions, palettes, light
heights and spawn room while keeping the same seven functions. No C rebuild is
needed.

## Materials

No new texture recipes were generated. Existing catalogue suitability:

| Recipe | Suggested use |
|---|---|
| steel-brushed | bridge, medical, laboratory wall/trim |
| aluminium-machined | bridge/laboratory ceiling and clean panels |
| steel-corroded | engineering, cargo, storage |
| paint-worn | crew quarters, storage panels |
| floor-industrial | all floors and corridors |
| bulkhead-recessed | medical/bridge walls and panels |
| door-armoured | portal frames / future cargo doors |
| vent-grille | engineering ceiling/vent panels |

Palettes 0/1/2 select among the six materials loaded from the accepted GCS-7
`ai-session` scene. Material generation remains separate from architecture; no
per-room texture duplication.

## Commands

```sh
cd experiments/glon-gcs10-architecture/host
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs10-architecture make
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs10-architecture \
  ./build/glon-gcs10 --arch specs/spaceship.glon
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs10-architecture \
  ./build/glon-gcs10 --arch-test specs/spaceship.glon
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs10-architecture \
  ./build/glon-gcs10 --arch-bench specs/spaceship.glon 600 0
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs10-architecture \
  ./build/glon-gcs10 --grid-bench 10 10 42 600 0
```

`--arch specs/spaceship-alt.glon`, `--arch-test specs/spaceship-mixed.glon` and
the existing `--grid`/`--grid-test` modes are available.

## Windows demonstrations

`host/build-windows.sh` packages `dist/windows/run-gcs10.bat`. It starts
`specs/spaceship.glon`. Change the spec path or edit the spec file; no C rebuild.

The packaged exe was cross-built with Zig/raylib 5.5 and run through Windows
interop for `--arch-test` and benchmarks. No physical playtest is claimed.

## Verification and measurements

- Spaceship: 7 rooms, 6 connections, 7 component records; deterministic hash
  `db807714427f60a9` repeated identically; collision/navigation PASS.
- Alternate spec: hash `d7ee669ae9c59759`; collision/navigation PASS.
- Mixed spec: 11 rooms, 11 connections, 11 components; hash
  `082fa02e0c2d1bb3`; collision/navigation PASS.
- Grid 100-room generation still passes: 100/180/100 records.
- GCS-7 material hashes/scenes pass; frozen S1 passes.

Windows, 1280×720, 600 frames, spaceship:

| Mode | Avg ms | p95 ms | FPS | Box submissions | Triangles |
|---|---:|---:|---:|---:|---:|
| stationary | 0.799 | 1.572 | 1252.0 | 78 | 936 |
| traversal | 0.844 | 1.600 | 1184.6 | 78 | 936 |

Spaceship startup/resources: build 3.951 ms; ingest 0.013 ms; geometry
0.003 ms; material 79.013 ms; total startup 321.569 ms; host arrays 800 B;
retained textures 2,097,152 B; loader 44,787 cells; heap 34,208; GC 1.
Mixed 300-frame stationary: 0.875 ms / 1142.7 FPS, 132 boxes, 1,584 triangles.
Alt 300-frame stationary: 0.967 ms / 1034.3 FPS.

## Limitations

- Room names/purposes are not in descriptor v1 and are not displayed by the host.
- Rooms are axis-aligned rectangles; connections require parallel facing walls
  with aligned centres. No rotated/curved rooms, multi-floor, polygons, CSG or
  arbitrary portals.
- No overlap solver; the supplied specs are authored to avoid overlaps.
- Components are descriptor records only; no door/switch/light scaling.
- Phase B uses open portals only.
- No editor, excessive GUI, renderer optimisation or physical Windows playtest.
- Mixed construction joins a grid annex through one explicit portal; it is not
  arbitrary stitching of unrelated graphs.
