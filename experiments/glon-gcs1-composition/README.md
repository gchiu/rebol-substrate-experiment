# GCS-1 — Glon component composition in a raylib 3D host

This is an isolated experiment on branch `glon-gcs1-composition`, based on the
verified structured component ABI at `71d2013`. It does not modify the archived
AVP, raylib POC, language website or production branches.

## Demonstration

The medical bay contains:

- the existing automatic sliding door;
- one visible wall switch;
- one linked ceiling light and one unlinked auxiliary light;
- six treatment beds and a short corridor.

Glon owns the door, switch, light and the switch→light connection. The native
host owns input, wall-switch distance query, camera, rendering, door collision
and native object handles.

Expected composition:

```text
player E interaction -> Glon switch 0 toggles
switch 0            -> Glon light 0 (link data)
switch 1            -> no link; light 1 remains off
door 0..6           -> independent proximity/obstruction behaviour
```

## Build and run

Raylib 5.5 is built in `/tmp` as in the previous experiment. See
`evidence/raylib-build.txt` or rebuild with the commands in the prior raylib
POC README.

```sh
make -C experiments/glon-gcs1-composition -j2
cd experiments/glon-gcs1-composition
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-gcs1
```

Controls: WASD move, mouse look, E interact with the wall switch, Escape exit.

```sh
make test          # deterministic headless tests
make shots         # screenshots into evidence/
make bench         # one-door frame benchmark
make bench7        # seven-door frame benchmark
```

## Component description

`scene.gcs` is the inspectable, fixed-capacity description:

```text
component door 0 host=door.0 init=0
component switch 0 host=switch.0 init=0
component switch 1 host=none init=0
component light 0 host=light.0 init=0
component light 1 host=light.1 init=0
link switch 0 light 0
```

Seven door definitions are present in the actual file. Types are `door`,
`switch`, `light`; IDs are stable per type. Host object names are validated.
Connections are represented by `link switch S light L` rows; no C connection
logic exists.

The host saves this format to `evidence/scene-saved.gcs` and reloads it into a
fresh Glon session for the reload test.

## Files

- `host-components.glon` — reusable door + switch + light behaviour, event
  tables and logical link application.
- `glon_raylib_host.c` — raylib host, native distance/collision, component
  event dispatch and structured state reads.
- `scene.gcs` — component description and connection.
- `HOST-ABI.md` — structured host interface.
- `COMPONENT-ABI.md` — component description, ownership, links, capacity and
  extension notes.
- `ASSESSMENT.md` — GCS-1 result, tests, performance and limitations.
- `evidence/` — tests, performance, screenshots and saved configuration.

No audio is implemented. No Windows build is provided.
