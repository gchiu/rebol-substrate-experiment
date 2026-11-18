# GCS-5 texture-graph operation catalogue

Status: implemented reference for the bounded host-side graph evaluator. This is
declarative data, not Glon syntax and not an executable language.

## Limits and conventions

- Image size: one of 64..256 pixels, square RGBA8.
- Max 4 textures/graphs per scene; max 16 nodes per graph, node IDs must be
  exactly `0..N-1` in topological order.
- A node may reference only earlier node IDs (`input`, `a`, `b`). Forward
  references and cycles are rejected before evaluation.
- One `output node=N` per texture is required.
- Coordinates are integer pixel centres `x,y` in `0..size-1`; image origin is
  top-left. Rotation degrees are counter-clockwise in image space. Sampling is
  nearest-neighbour. Transform samples outside the input produce transparent
  black RGBA(0,0,0,0).
- All channels are 0..255. Colour records are `r,g,b` or `r,g,b,a`.
- Generated images are cached by graph definition (including size, glyph
  identity and node parameters) and reused for identical graphs.
- Material graph assignment is host-only: `material <id> type=graph texture=<id>
  repeat=<world-units-per-texture>`; surface records reference material IDs.
- `repeat` is bounded 0.05..16 and controls repeat-aware UV extent, not graph
  generation. It does not affect pixels or collision.

## Nodes

### `solid`
- Inputs: none.
- Params: `colour=r,g,b[,a]` (required; default alpha 255).
- Output: constant RGBA.

### `noise`
- Inputs: none.
- Params: `seed=<0..2^31-1>`, `frequency=<1..64>` required.
- Output: seeded integer hash noise, grayscale RGBA, block size `frequency`.

### `gradient`
- Inputs: none.
- Params: `dir=x|y|diag` required.
- Output: grayscale linear ramp across the graph extent.

### `glyph`
- Inputs: none.
- Params: `char=g|R`, `scale=<1..16>` (parsed as `scale` or `sx`).
- Output: white 8x8 bitmap glyph scaled by nearest-neighbour and centred on
  transparent black. Embedded source: project-authored 8x8 bitmaps for `g` and
  `R`; 16 bytes total. No OS font dependency.

### `transform`
- Inputs: one `input=<earlier node>`.
- Params: `sx=<nonzero -16..16>`, `sy=<nonzero -16..16>`,
  `rotation=<-360..360>`, `tx=<-256..256>`, `ty=<-256..256>`.
- Output: inverse-sampled input around image centre; outside is transparent.

### `tile`
- Inputs: one `input`.
- Params: `nx=<1..64>`, `ny=<1..64>`.
- Output: source coordinate sampled as `(x*nx)%width`, `(y*ny)%height`;
  repeats the input pattern.

### `blend`
- Inputs: `a=<earlier node>`, `b=<earlier node>`.
- Params: `mode=multiply|add|screen`, `amount=<0..1>`.
- Output: per-channel blend of a/b, with `amount` lerp; alpha from `a`.
  Multiply: `a*b/255`; add: `a+b`; screen: `255-(255-a)*(255-b)/255`.

### `colourise`
- Inputs: one `input`.
- Params: `low=r,g,b`, `high=r,g,b`.
- Output: grayscale luminance mapped linearly to low/high RGB; input alpha
  preserved.

### `emboss`
- Inputs: one `input`.
- Params: `strength=<0..2>`, `dir=x|y|diag`.
- Output: grayscale input plus directional difference against x+1/y+1
  neighbour, clamped. This is baked simulated relief, not normal mapping.

## Graph record example

```text
texture 0 size=256
node 0 op=solid colour=28,34,38,255
node 1 op=glyph char=g scale=8
node 2 op=transform input=1 sx=3.0 sy=0.5 rotation=35
node 3 op=tile input=2 nx=8 ny=6
node 4 op=noise seed=42 frequency=16
node 5 op=blend a=3 b=4 mode=multiply amount=0.2
node 6 op=emboss input=5 strength=0.8 dir=diag
node 7 op=colourise input=6 low=28,34,38 high=130,145,155
output node=7
material 0 type=graph texture=0 repeat=2.0
surface wall material=0
```

## Invalid examples

- `node 0 op=transform input=1 ...` — forward reference.
- `node 0 op=transform sx=2 sy=1` — missing input.
- `node 0 op=noise frequency=999` — out of range.
- `texture 3 size=1024` — over size limit.
- `material 0 type=graph texture=9` — missing graph.
- duplicate node/texture IDs, duplicate output, unknown ops or extra
  references are rejected before generation.

## Machine-readability

`texture-ops.json` mirrors this catalogue for an independent authoring model.

---

**GCS-6 note:** OpenKTG is a separate backend with different semantics. See
`OPENKTG-OPS.md` and `openktg-ops.json`; do not treat GCS-5 operation names as
interchangeable with OpenKTG operations.
