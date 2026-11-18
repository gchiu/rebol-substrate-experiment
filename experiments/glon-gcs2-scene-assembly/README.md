# GCS-2 — data-driven Glon scene assembly

This experiment is based on the verified GCS-1 checkpoint and demonstrates
three distinct 3D scenes through the same raylib executable and the same
`host-components.glon` behaviour source.

## Scenes

- **Medical bay** (`scene.gcs`): seven logical automatic doors, two
  switches, two lights, six beds, linked/unlinked lights, short corridor.
- **Control room** (`scene-control-room.gcs`): one automatic door, two
  switches and two lights; switch 0→light 0, switch 1→light 1.
- **Third scene** (`scene-third.gcs` / `scene-third-acceptance.gcs`): one
  room, one door, one switch and one light, assembled entirely in
  configuration.

Glon owns door, switch and light behaviour and all logical links. The host
loads/validates scene data, derives geometry, collision, placement and
rendering, and supplies native distance/interaction.

## Build and run

Raylib 5.5 is built in `/tmp` (see `evidence/raylib-build.txt`).

```sh
make -C experiments/glon-gcs2-scene-assembly -j2
cd experiments/glon-gcs2-scene-assembly

# medical (default)
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-gcs2

# control room / third scene
GLON_ROOT=$(cd ../.. && pwd) GCS_CONFIG=scene-control-room.gcs ./build/glon-gcs2
GLON_ROOT=$(cd ../.. && pwd) GCS_CONFIG=scene-third.gcs ./build/glon-gcs2
```

Controls: WASD, mouse, E at a visible switch, Escape.

```sh
make test          # medical + control + third + negative config validation
make shots            # medical screenshots into evidence/medical
make shots-control    # control-room screenshots
make shots-third      # third-scene screenshots
make bench7           # medical 7-door benchmark
GCS_CONFIG=scene-control-room.gcs make bench   # control benchmark
```

## Scene description

See `SCENE-FORMAT.md` and `COMPONENT-ABI.md`. The format is plain text with
`scene`, `room`, `spawn`, `corridor`, `component`, `place`, `prop bed`, and
`link` records. It contains no expressions or executable code.

Example:

```text
scene control-room
room width=12.0 depth=9.0 height=4.0
spawn x=0.0 y=1.7 z=3.0 yaw=0
corridor width=3.0 depth=3.0
component door 0 host=door.0 init=0
place door 0 x=0.0 y=0.0 z=-4.5 rotation=0 width=3.0
component switch 0 host=switch.0 init=0
place switch 0 x=-3.0 y=1.2 z=-4.45 rotation=0 width=0.4
component light 0 host=light.0 init=0
place light 0 x=-3.0 y=3.3 z=0.0 rotation=0 width=2.2
link switch 0 light 0
```

## Files

- `host-components.glon` — same reusable door/switch/light behaviour.
- `glon_raylib_host.c` — scene loader/validator, geometry/collision derivation,
  raylib rendering, native input and structured Glon ABI.
- `scene.gcs`, `scene-control-room.gcs`, `scene-third.gcs`,
  `scene-third-acceptance.gcs`.
- `SCENE-FORMAT.md`, `HOST-ABI.md`, `COMPONENT-ABI.md`, `ASSESSMENT.md`.
- `tests/test_scene_config.sh` — negative scene validation.
- `evidence/` — tests, performance, hashes, scene files and screenshots.

No audio, Windows build or production collision/navigation library is included.
