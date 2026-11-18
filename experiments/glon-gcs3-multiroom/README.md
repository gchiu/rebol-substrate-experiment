# GCS-3 — multi-room spatial composition

This experiment extends GCS-2 with a bounded room graph. It demonstrates a
two-room research wing and a post-freeze three-room layout through the same
raylib executable and the same `host-components.glon` Glon behaviour source.

## Scenes

- GCS-2 legacy scenes remain: `scene.gcs` medical bay, control room, third
  scene. They use the legacy single-room records and are still tested.
- `scene-multiroom.gcs`: Room A medical treatment + Room B control room,
  connected by a short corridor and one automatic door. Room A has beds,
  switch 0→light 0; Room B has switch 1→light 1.
- `scene-multiroom-3.gcs`: three connected rooms.
- `scene-multiroom-3-accept.gcs`: a different three-room L-shaped layout
  written after executable/source freeze; loaded unchanged (no-code).

Glon owns door, switch and light behaviour/links. The host owns scene
parsing/validation, room/corridor geometry, wall openings, collision, camera,
input, rendering and host object associations.

## Build and run

Raylib 5.5 is built in `/tmp` (see `evidence/raylib-build.txt`).

```sh
make -C experiments/glon-gcs3-multiroom -j2
cd experiments/glon-gcs3-multiroom

# GCS-2 medical (legacy compatibility)
GCS_CONFIG=scene.gcs ./build/glon-gcs3

# Two-room research wing
GCS_CONFIG=scene-multiroom.gcs ./build/glon-gcs3

# Post-freeze three-room layout
GCS_CONFIG=scene-multiroom-3-accept.gcs ./build/glon-gcs3
```

Use `GLON_ROOT=$(cd ../.. && pwd)` as in previous experiments. Controls: WASD,
mouse, E at a switch, Escape.

```sh
make test              # GCS-2, two-room, three-room, negative configs
make shots-multi       # two-room screenshots
make shots-multi3      # three-room screenshots
make shots-acceptance3 # post-freeze acceptance screenshots
make bench             # current scene benchmark
```

## Scene format

See `SCENE-FORMAT.md`. Multi-room records:

```text
room <id> x=<world> z=<world> width=<m> depth=<m> height=<m>
connect room=A wall=front to=B wall=back door=<id> width=<m>
spawn room=<id> x=<local> y=<m> z=<local> yaw=<deg>
component <type> <id> host=<object|none> init=<0|1>
place <type> <id> room=<id> x=<local> y=<m> z=<local> rotation=<deg> width=<m>
prop bed <id> room=<id> x=<local> y=<m> z=<local> rotation=<deg>
link switch <id> light <id>
```

Room `x,z` are world centres; `place`/`prop` coordinates are room-local. Doors
are derived from connection records (one door per connection). Up to four
rooms/connections, with one opening per room wall. Existing single-room scenes
without `room <id>`/`connect` continue to use the GCS-2 parser.

## Files

- `host-components.glon` — reusable Glon door/switch/light behaviour.
- `glon_raylib_host.c` — legacy and multi-room loaders, geometry/collision,
  raylib rendering, structured ABI.
- `scene.gcs`, `scene-control-room.gcs`, `scene-third.gcs` — preserved GCS-2.
- `scene-multiroom.gcs`, `scene-multiroom-3.gcs`,
  `scene-multiroom-3-accept.gcs` — GCS-3.
- `SCENE-FORMAT.md`, `HOST-ABI.md`, `COMPONENT-ABI.md`, `ASSESSMENT.md`.
- `tests/test_scene_config.sh`, `tests/test_multiroom_config.sh`.
- `evidence/` — tests, hashes, performance, screenshots.

## Result

The two-room demo passes closed/open door passage, independent switches/lights,
save/reload and 1,000 updates with loader stable at **43,316** cells. The
three-room acceptance layout passed after freezing the executable and sources;
hashes remained identical. No performance improvement is claimed.
