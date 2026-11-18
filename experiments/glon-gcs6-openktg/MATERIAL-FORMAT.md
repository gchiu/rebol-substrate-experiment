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

## Graph materials (GCS-5)

The third material type is a reference to a graph:

```text
material <id> type=graph texture=<graph-id> repeat=<0.05..16>
```

The graph and its nodes are defined by `texture`/`node`/`output` records in the
same scene. Graph materials use the host graph evaluator/cache (max 4 graphs,
16 nodes, 8 cache recipes); they are not fixed-family recipes and do not accept
fixed-family parameters. `repeat` affects UV extent only. See
`TEXTURE-GRAPH-OPS.md`.

Fixed GCS-4 families and their pixel-generation semantics are unchanged.

## OpenKTG materials (GCS-6)

The fourth material selection form is:

```text
material <id> type=openktg graph=<name> [normal=<name>] repeat=<0.05..16>
```

`backend=openktg graph=<name>` is an accepted alias. `graph` must name an
OpenKTG graph in the same scene; `normal` optionally names an auxiliary normal
map. `repeat` affects UV extent only. OpenKTG materials use the separate
OpenKTG cache and do not share entries with GCS-5 graph materials. Fixed GCS-4
families and GCS-5 `type=graph texture=<id>` remain unchanged.

OpenKTG generates RGBA16 images internally and converts deterministically to
RGBA8; conversion and budget semantics are in `OPENKTG-OPS.md` and
`RESOURCE-BUDGETS.md`.
