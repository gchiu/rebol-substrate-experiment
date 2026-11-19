# GCS-9 — procedural world construction

Phase A only. No host ingestion, renderer optimisation or component-state
scaling is implemented.

Base: accepted GCS-7 documentation commit `4f656ed`.
Implementation commit: `ecd4c06`. No GCS-7 asset or behaviour was changed.

## What is implemented

- Loadable `world.glon` construction vocabulary.
- One high-level command, `world/build-grid rows cols seed`.
- A generic flat descriptor with rooms, connections, component placements and
  spawn, independent of the grid recipe.
- Deterministic bounded LCG variation and material-palette selection.
- A Phase A verifier that checks counts, IDs, references, reachability,
  reproducibility and variation for 1, 10 and 100 rooms.

## Commands

```sh
cd experiments/glon-gcs9-procedural
make test
```

The verifier loads `jupyter/prelude.glon` and `world.glon`, then runs the same
command with `1 1 42`, `2 5 42` and `10 10 42`.

## Verified Phase A results

Configuration: Linux/WSL, 64K reference map, default managed heap
`[32768,40000)`, loader heap `[40000,54800)`, `-O2`.

| Case | Rooms | Connections | Components | Descriptor cells |
|---|---:|---:|---:|---:|
| 1×1 | 1 | 0 | 1 | 27 |
| 2×5 | 10 | 13 | 10 | 262 |
| 10×10 | 100 | 180 | 100 | 2,871 |

- `world.glon`: 7,581 bytes.
- Loader after prelude: 41,228 cells; after `world.glon`: 42,482 cells;
  after parsing the largest command block: 42,598 cells. Construction does not
  grow the loader.
- 100-room managed heap high: 37,312 cells (before construction: 34,416).
  Headroom to the managed-heap limit is 2,688 cells.
- 100-room construction: 120.219 ms in the recorded evidence run; three
  repeated runs were 125.258, 123.126 and 124.677 ms (median 124.677 ms).
  GC count 2.
- Same-seed hashes match; different seeds differ:
  - 1 room: `effa201b2a8c37e1`, seed+1 `d86a413d29503a41`
  - 10 rooms: `43a5e94c10692c3b`, seed+1 `e26dd321eba1d88b`
  - 100 rooms: `250146968fdd80f1`, seed+1 `0774e29757b74121`
- After the verifier copies/hashes the descriptor, explicit collection reclaims
  3,904 cells for the 100-room case. Reclamation is therefore possible after
  host ingestion; no persistent global retains the construction block.
- Reachability, unique IDs, valid references, positive dimensions and portal
  widths pass for all three cases.

Evidence: `evidence/phase-a-test.txt`.

## Important limitation found

The first per-room recursive implementation exhausted the return stack at 100
rooms (`RP` guard at 16,412 cells), even though managed heap allocation fit.
The fixed generator batches ten rooms per recursion frame and separates
connection iteration into row/column recursion. This is a generator change only;
no frozen S1, parser, evaluator, GC or memory-map change was made.

## Not implemented

- Host descriptor ingestion and dynamic host arrays (Phase B).
- Rendering or navigation of the generated world (Phase B).
- Dynamic door/switch/light state scaling (Phase C).
- Renderer culling/optimisation (deferred until a Phase B baseline).
- 180 dynamic doors; Phase A connections are open portals.

## Phase B — host ingestion and 1/10/100-room rendering

Phase B implementation: `d055e24`.
Phase B integrates the Phase A descriptor with a raylib host. The host contains
no grid construction algorithm: it starts `world/build-grid`, copies the generic
descriptor into dynamically allocated arrays, validates it, derives corridor
geometry and renders the rooms.

### Commands

```sh
cd experiments/glon-gcs9-procedural/host
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs9-procedural make
# Override RAYLIB_SRC/RAYLIB_LIB if raylib 5.5 is elsewhere.
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs9-procedural \
  ./build/glon-gcs9 --grid 10 10 42
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs9-procedural \
  ./build/glon-gcs9 --grid-bench 10 10 42 600 0
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs9-procedural \
  ./build/glon-gcs9 --grid-bench 10 10 42 600 1
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs9-procedural \
  ./build/glon-gcs9 --grid-test
```

Controls: `WASD` move, mouse look, `ESC` exit.

### Windows demonstration

`host/build-windows.sh` cross-builds with Zig and packages:

```text
dist/windows/
  glon-gcs9.exe
  run-gcs9.bat
  README-WINDOWS.txt
  glon-root/jupyter/prelude.glon
  glon-root/experiments/glon-gcs9-procedural/world.glon
  glon-root/experiments/glon-gcs7-material-library/scenes/ai-session.gcs
```

Run `dist/windows/run-gcs9.bat` on Windows. It starts the 10×10, 100-room,
180-open-portal world. The packaged exe was executed through Windows interop for
`--grid-test` and for stationary/traversal benchmarks; this is not a physical
playtest acceptance.

### Verified behaviour

- 1×1, 2×5 and 10×10 descriptors ingest into host arrays with the exact
  room/connection/component counts.
- Rooms, portals and component records are represented; spawn and furthest-room
  navigation pass.
- Collision samples pass in every room and at every portal midpoint; a stepped
  player walk from spawn reaches the furthest room.
- Six malformed descriptor mutations are rejected: bad counts, spawn, room
  width, palette, connection reference and component room.
- Descriptor storage is collected after host ingestion (3,232 cells reclaimed
  in the test) and ten repeated 100-room constructions keep host bytes at
  15,104 with no growing managed heap.
- Existing GCS-7 scenes and material hashes still pass; frozen S1 passes.

### Windows measurements at 1280×720, 600 frames

| Rooms | Mode | Avg ms | p95 ms | FPS | Box submissions/frame | Triangles/frame |
|---:|---|---:|---:|---:|---:|---:|
| 1 | stationary | 1.278 | 2.250 | 782.2 | 6 | 72 |
| 1 | traversal | 1.091 | 2.127 | 916.5 | 6 | 72 |
| 10 | stationary | 1.100 | 2.418 | 908.8 | 138 | 1,656 |
| 10 | traversal | 1.279 | 2.708 | 782.0 | 138 | 1,656 |
| 100 | stationary | 2.849 | 3.362 | 351.0 | 1,680 | 20,160 |
| 100 | traversal | 3.196 | 3.856 | 312.9 | 1,680 | 20,160 |

`Box submissions` is the geometry submission count; raylib batches these into
GPU draw calls, so it is not an exact GL draw-call count.

Startup/resource figures at 100 rooms (Windows):
- Glon build 114.431 ms; ingestion 0.021 ms; geometry 0.016 ms; material
  preparation 84.514 ms; total startup 482.115 ms in that run.
- Host arrays 15,104 bytes; retained texture memory 2,097,152 bytes.
- Loader 42,518 cells; managed heap 36,304 cells; GC count 1.
- Collision query cost measured at 199.5–295.7 ns/query on the two hosts.

Windows benchmark numbers are host-load sensitive; Linux/WSLg with 120 frames
measured 90.6 FPS stationary and 88.0 FPS traversal for 100 rooms.

### Phase B limits

- Open portals only; no dynamic door/switch/light scaling.
- No renderer culling or optimisation was added before the measurements above.
- No per-room textures; existing GCS-7 materials are reused by palette mapping.
- Windows runtime was executed via interop, not accepted on a physical Windows
  machine. No push/merge/tag/release.
