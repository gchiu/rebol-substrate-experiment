# Glon + raylib first 3D host POC

This is an isolated architectural proof, branched from the archived AVP G6N.2
checkpoint `ee106b7`. It does not modify the archived branch, frozen S1, the
interpreter or the production website.

## What it demonstrates

- raylib 5.5 renders a procedural 3D medical bay: room, six treatment beds,
  first-person camera, simple lighting, one automatic sliding door and a short
  corridor.
- Glon owns the automatic door state machine: near/blocked inputs, target,
  aperture, delay, closing and obstruction reversal.
- The native host owns input, camera, rendering, native distance queries,
  collision and door mesh positions.
- There is no C copy of the Glon door state machine.

## Raylib

Raylib was not installed on the host. It was built from the pinned 5.5 source
release in `/tmp` (not vendored, no system package changes):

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

Environment used: raylib `5.5.0`, GCC 11.4, CMake 3.22, X11, OpenGL 4.2
compatibility via WSLg D3D12 (AMD Radeon). Raylib reported GLFW/X11 and desktop
OpenGL 4.2.

## Build and run

From the repository root:

```sh
make -C experiments/glon-raylib-host -j2
cd experiments/glon-raylib-host
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host
```

The binary default is one visible automatic door. Use `GLON_DOORS=7` for the
seven-door benchmark/visual mode.

Other modes:

```sh
# deterministic headless test (no window)
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host --test

# screenshots (writes 00..03 to evidence/)
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host --shots evidence

# frame benchmark: one visible door / seven doors
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host --bench 600
GLON_ROOT=$(cd ../.. && pwd) ./build/glon-raylib-host --bench7 600
```

`make test`, `make shots`, `make bench` and `make bench7` wrap those commands.
The Makefile defaults to the `/tmp` raylib build; override `RAYLIB_SRC` and
`RAYLIB_LIB` if built elsewhere.

## Files

- `host-door.glon` — Glon-authoritative 7-slot door behaviour.
- `glon_raylib_host.c` — raylib camera/input/render/native collision host and
  pre-parsed Glon input/status blocks.
- `HOST-ABI.md` — narrow host interface contract.
- `ASSESSMENT.md` — suitability assessment and measured limitations.
- `evidence/` — screenshots, tests and performance records.

No audio is implemented in this first POC. No Windows build is provided yet.
