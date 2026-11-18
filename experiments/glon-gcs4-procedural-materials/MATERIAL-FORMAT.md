# GCS-4 procedural material format

## Scene records

Materials are host-side records in `scene.gcs`:

```text
material <id> type=brushed-metal|floor-plate|control-panel seed=<int> base=<r,g,b> \
  grain=horizontal|vertical frequency=<1..64> strength=<0..1> scratches=<0|1> \
  plate=<1..64> seam=<0..0.5> wear=<0..1> grid=<2..64> density=<0..1> glow=<0..4> \
  indicator=<r,g,b>

surface wall|floor|ceiling|door|bed|panel material=<id>
```

- Material IDs are unique; surfaces may reference only defined IDs.
- Unsupported types, duplicate IDs/surfaces, out-of-range values and invalid
  references are rejected.
- Materials are global to a scene; multi-room scenes apply them to all rooms.
- No expressions, includes or executable content.

## Implemented families

- **brushed-metal:** base, grain direction/frequency, strength, seed, optional
  scratches.
- **floor-plate:** base, plate size, seam width, wear, seed.
- **control-panel:** base, grid, indicator colour/density/glow, seed.

## Generation

- 256×256 RGBA images generated once at scene load (host CPU), uploaded once
  after the raylib window/context exists.
- Deterministic integer hash/xorshift-style pixel noise; fixed parameters and
  seed produce identical pixels in the same environment. Cross-platform pixel
  identity is not claimed because colour/float conversions are not fixed.
- Bounded cache: max 8 recipes; identical recipes share a cache slot; max
  texture dimensions fixed at 256; no per-frame regeneration.
- CPU images are retained for cache identity/pixel hashing and released with
  textures at scene cleanup. CPU/GPU memory is 262,144 bytes per 256² RGBA
  texture.
- Material pixel hashes are FNV-1a over the RGBA bytes.

## Assignment

`surface` maps wall/floor/ceiling/door/bed/panel to a material. Geometry,
collision and Glon component state remain unchanged; material binding is
rendering-only.
