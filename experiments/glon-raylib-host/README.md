# Glon + raylib component ABI POC

This worktree continues the archived raylib POC (`75ffd6f`) with a structured
component ABI. It is isolated on `glon-raylib-host-poc` from base `ee106b7`.
The archived AVP branch stays untouched.

## What it demonstrates

- raylib 5.5.0 renders a procedural medical bay: room, six beds, first-person
  camera, simple lighting, one automatic sliding door and a short corridor.
- One reusable Glon door definition drives seven independent instances.
- Glon owns `open`, `target`, `timer`, proximity timing, closing and obstruction
  reversal.
- The native host supplies `near`/`blocked` (raylib distance and collision),
  renders geometry and positions the door mesh.
- Input uses edge-triggered G1A live events; state is read with
  `r0_s1_result`. No stdout application protocol and no 28 input blocks.
- No C door state machine and no duplicated Glon source per door.

## Raylib

Raylib was not installed. The POC builds a pinned **5.5.0** source release in
`/tmp` (not vendored, no system package changes):

```sh
mkdir -p /tmp/glon-raylib-build && cd /tmp/glon-raylib-build
curl -fL -o raylib-5.5.tar.gz \
  https://github.com/raysan5/raylib/archive/refs/tags/5.5.tar.gz
tar xzf raylib-5.5.tar.gz
cmake -S raylib-5.5 -B build -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF \
  -DPLATFORM=Desktop -DUSE_WAYLAND=OFF
cmake --build build -j2
```

Environment: GCC 11.4, CMake 3.22, X11, GLFW/X11, OpenGL 4.2 via WSLg D3D12.

## Build and run

```sh
make -C experiments/glon-raylib-host -j2
cd experiments/glon-raylib-host
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host
```

`GLON_DOORS=7` selects seven visual/benchmark instances. Controls: WASD, mouse,
Escape.

```sh
# deterministic headless component tests
make test

# screenshots into evidence/
make shots

# frame benchmarks, one and seven doors
make bench
make bench7
```

The Makefile uses `/tmp` raylib by default; override `RAYLIB_SRC`/`RAYLIB_LIB`.

## Files

- `host-component.glon` — reusable seven-slot Glon door component and event
  table. This is the implemented ABI source.
- `host-door.glon` — archived POC source from commit `75ffd6f`; the current host
  does not load it.
- `glon_raylib_host.c` — raylib host, native spatial layer, G1A live events and
  structured `r0_s1_result` state reads.
- `HOST-ABI.md` — implemented host/Glon contract.
- `COMPONENT-ABI.md` — general component interface, current door type and
  proposed future types.
- `ASSESSMENT.md` — results, performance comparison and architectural judgment.
- `evidence/` — screenshots, test output, POC and ABI performance records.

No audio is implemented. No Windows build is provided.
