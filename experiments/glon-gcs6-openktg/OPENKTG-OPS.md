# GCS-6 OpenKTG backend operation catalogue

Backend identity: `openktg`  
Backend version: `8c8f82c2ae01133370e649bbc05916e7aceecadd` (Farbrausch `fr_public`, `ktg/`)  
Adapter: `oktg_adapter.cpp` / `oktg_adapter.h` (C ABI); upstream OpenKTG source is unmodified.

This is a declarative host-side graph vocabulary. It is not Glon syntax and does
not execute inside the Glon interpreter. The same catalogue is mirrored in
`openktg-ops.json`.

## Scene records

```text
openktg <name> size=256
oktg_node <id> op=<operation> ...
oktg_output node=<id>

material <id> type=openktg graph=<name> [normal=<name>] repeat=<0.05..16>
```

`backend=openktg graph=<name>` is accepted as an alias for `type=openktg`.
Existing GCS-4 material families and GCS-5 `type=graph texture=<id>` remain
unchanged. `normal=<name>` names a second OpenKTG graph whose output is an
auxiliary normal map; it is retained as data and is not used by the current
fixed-function renderer.

## Limits

- Graph size exactly 256×256; max 8 graphs/scene; max 32 nodes/graph.
- Node IDs exactly `0..N-1`; references must name earlier IDs (acyclic).
- One `oktg_output` per graph. Duplicate names/nodes/outputs are rejected.
- Max live OpenKTG image bytes: 8 MiB. Max retained final RGBA8 bytes: 2 MiB.
- Max unique final materials: 8. All bounds are checked before/while evaluating;
  graph definition is validated before allocation.
- Names: ASCII alphanumeric, `_` and `-`, max 63 characters.

## Coordinates and sampling

OpenKTG images use normalized `u,v` (0..1) and bilinear/nearest sampling as
implemented by `GenTexture`. The adapter uses wrapped bilinear sampling for
`transform`, `tile`, `distort` and `blur` unless noted. `transform` maps output
coordinates through `sx,sy,rotation,tx,ty` around image centre; `sx/sy > 1`
zooms in. `tile` uses `nx,ny` wrap repetitions around the centre. Coordinates
are not the same as GCS-5 graph coordinates; do not assume interchangeable
recipes.

## Numerical representation

OpenKTG `Pixel` is four 16-bit channels (RGBA). `Pixel::Init` from 8-bit source
replicates each byte (`v*257`), so 0 -> 0 and 255 -> 65535. The adapter converts
to raylib RGBA8 with arithmetic `channel >> 8`, exact for the tested min/mid/max
values. There is no gamma conversion: colour, height and normal data are passed
as stored. Normal maps are data (R=X, G=Y, B=Z; OpenKTG DeriveNormals centred at
32768), not display colours. Baked lighting is an image result of `bump`.

## Operations

### `flat`
- Inputs: none.
- Params: `colour=r,g,b[,a]` required; defaults alpha 255.
- Output: constant RGBA. Implemented with OpenKTG `LinearCombine`.

### `gradient`
- Inputs: none.
- Params: `low=r,g,b`, `high=r,g,b` (default black/white).
- Output: horizontal black-to-white/ramp gradient built from a 2×1 OpenKTG image
  and `Paste`; stored as RGBA.

### `noise`
- Inputs: none.
- Params: `freq_x=0..7`, `freq_y=0..7`, `octaves=1..8`,
  `fadeoff=0.1..1.5`, `seed>=0`, `mode=white|bandlimit[,abs][,normalize]`,
  `low=r,g,b`, `high=r,g,b`.
- Output: OpenKTG `Noise` sampling a horizontal low/high gradient. `freq_*`
  are exponent parameters; `bandlimit` selects Perlin-like noise.

### `cells`
- Inputs: none.
- Params: `count=1..128`, `seed>=0`, `mode=inner|outer`, `low`, `high`.
- Output: OpenKTG `Cells` with deterministic centres generated from `seed`.
  The adapter supplies centres and a low/high gradient; upstream performs the
  cell evaluation.

### `glyph`
- Inputs: none.
- Params: `char=g|R`, `scale=1..16`.
- Output: external 8×8 embedded glyph mask, nearest-scaled and centred on black.
  This is adapter-owned source data, not an OS font. Provenance: original GCS-5
  embedded glyph bytes (`g=3c 42 40 5e 42 42 3e 02`, `R=7c 42 42 7c 48 44 42 42`).

### `transform`
- Inputs: `input`.
- Params: `sx,sy` nonzero, absolute <=16; `rotation` degrees, absolute <=360;
  `tx,ty` absolute <=2.
- Output: OpenKTG `CoordMatrixTransform` with wrapped bilinear sampling.

### `tile`
- Inputs: `input`.
- Params: `nx,ny=1..64`.
- Output: OpenKTG `CoordMatrixTransform` with wrapped sampling and repeat matrix.

### `blend`
- Inputs: `a`, `b`.
- Params: `mode=multiply|add|screen|over`, `amount=0..1`.
- Output: OpenKTG `Paste` for the combine mode, followed by `LinearCombine`
  when `amount<1` to mix the result with `a`. This is not a claim of identity
  with GCS-5 blend math.

### `blur`
- Inputs: `input`.
- Params: `size_x,size_y=0..0.5`, `order=1..4`.
- Output: OpenKTG `Blur` with wrapped U/V. Upstream allocates two
  `max(width,height)` scratch rows (4 KiB at 256²), accounted by the adapter.

### `distort`
- Inputs: `input` carrier, `a` remap.
- Params: `strength=-0.5..0.5`.
- Output: OpenKTG `CoordRemap` using the remap texture's red/green channels;
  wrapped bilinear sampling.

### `normals`
- Inputs: `input`.
- Params: `strength=0..8`.
- Output: OpenKTG `Derive(DeriveNormals)`. Treat result as normal-map data.

### `bump`
- Inputs: `input` surface, `a` normals.
- Params: `px,py,pz,dx,dy,dz` light position/direction, `low` ambient RGB,
  `high` diffuse RGB.
- Output: OpenKTG `Bump` directional lighting. This is baked shading, not a
  runtime light or normal-mapped shader.

### `colourise`
- Inputs: `input`.
- Params: `low=r,g,b`, `high=r,g,b`.
- Output: OpenKTG `ColorMatrixTransform` mapping input luminance to the
  low/high range. This is a colour-grade, not a generic colour remap.

### `glowrect`
- Inputs: `input` background.
- Params: `nx,ny=1..8`, `size_x,size_y=0.01..1`, `low`, `high`.
- Output: adapter loops upstream `GlowRect` over an `nx×ny` grid, producing
  bevel/glow panel plates. Upstream performs each rectangle evaluation.

## Unsupported operation behaviour

Unknown `op=` names, unsupported params, forward/cycle references, wrong arity,
bad glyph, invalid blend/cell modes, out-of-range values, missing inputs, and
budget exhaustion are rejected with a non-zero result and a diagnostic on
stderr. No operation is silently substituted with another backend or algorithm.

## Determinism and cache

Generation is startup-only. The host validates the full graph, then:
- hashes a cache key of backend identity/version and the complete graph
  definition (graph name is not semantic and is ignored for sharing);
- shares a cached image between identical graph definitions;
- keeps separate GCS-5 and OpenKTG caches;
- repeats generation in `--oktg-test` and compares the first graph hash.

Determinism is verified in this Linux/raylib build. Cross-platform pixel
identity, floating-point edge cases and font-free glyph identity are not
claimed beyond the tested environment.
