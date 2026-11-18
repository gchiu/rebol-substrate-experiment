# GCS-3 assessment

## Result

**Complete.** Two connected rooms (Room A medical treatment, Room B control
room) run through the same raylib executable and `host-components.glon` source.
A post-freeze three-room L-shaped layout was created with configuration only and
passed with identical executable/source hashes.

## Existing spatial assumptions found

GCS-2 host code assumed one room centred at the origin, door 0 on the back wall,
one optional corridor, one wall-opening layout, one door collision plane, one
spawn/room boundary set and hardcoded geometry. GCS-3 removes those assumptions
for the multi-room path while preserving the legacy parser.

## Implementation

- Added bounded multi-room scene parser/validator and derived geometry.
- Up to 4 rooms; up to 6 connections; one door per connection; facing parallel
  walls only.
- Room-local placements and spawn; world-centre room positions.
- Derived floors/ceilings, walls with openings, corridors, door planes and
  collision union.
- Multiple door rendering/collision; same Glon component source/state.
- Legacy GCS-2 files still use the old parser and pass existing tests.

## Verification

`make test` passes:

- Two-room graph, room dimensions/positions, closed door collision/open passage.
- All connection doors, switch/lights in both rooms, switch/door independence.
- Multi-room save/reload and 1,000 updates.
- Three-room existing layout.
- Negative: duplicate room, invalid wall, impossible connection, overlapping
  rooms, duplicate door, out-of-bounds placement, disconnected graph, invalid
  room ID, malformed file.
- GCS-2 medical/control/third tests and negative single-room configs.
- Loader stable **43,316 → 43,316**; no HALT; frozen S1 passes.

## No-code acceptance

Frozen before creating `scene-multiroom-3-accept.gcs`:

- `build/glon-gcs3`: `6e721a178a24ff68e723502b6dce229fa2d8813538d624be00258fa5350bc805`
- `host-components.glon`: `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`
- `glon_raylib_host.c`: `9425ecfeb960cd3ce7cf8c9e57ac88f9dd5cb4c77f2b7f18524277d6778926f1`

The new three-room layout (different dimensions, positions, L-shaped graph)
passed door/switch/light/loader tests; hashes remained identical.

## Performance

Same WSLg/raylib 5.5/OpenGL 4.2 environment. Medians; five runs for regression/
demo, three for acceptance:

| Scene | Avg | p95 | Glon | Draw | Scene load | Loader |
|---|---:|---:|---:|---:|---:|---:|
| GCS-2 medical control | 13.527 ms | 20.596 ms | 1.856 ms | 11.557 ms | 17.536 ms | 43,316 |
| GCS-3 medical legacy | 13.301 ms | 19.892 ms | 1.499 ms | 11.800 ms | 18.536 ms | 43,316 |
| Two-room research wing | 12.047 ms | 19.180 ms | 0.479 ms | 11.573 ms | 18.079 ms | 43,316 |
| Three-room L | 12.878 ms | 19.752 ms | 1.467 ms | 11.410 ms | 16.986 ms | 43,316 |
| Acceptance three-room | 14.65 ms | 20.66 ms | 1.95 ms | 12.68 ms | 24.19 ms | 43,316 |

Collision microbench: ~15 ns/query two-room, ~16 ns three-room, ~26 ns
acceptance (point-in-space + door query). Static `MultiScene` 1888 B. Different
geometry/workloads; no performance improvement claimed.

## Windows

Zig 0.13.0 exists at `/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig`.
No Windows raylib library/DLL or Windows OpenGL/GLFW dependency set is available;
only the Linux static raylib build exists. No Windows build was attempted.
Required before future work: x86_64-windows-gnu raylib (static or DLL) and its
OpenGL/GLFW dependencies, then compilation plus native graphical tests.

## Limitations

- Facing parallel walls only; no general portals/multi-floor graph.
- 4 rooms/6 connections fixed; no dynamic creation.
- Only doors/switches/lights/beds; no elevators/actors/audio.
- Basic native collision; no production navigation.
- No Windows build or physical acceptance.
- GCS-3 is a bounded composition model, not a general engine/editor.
