# Translation record

Source names are from the acquired files. Target records are in
`materials/<id>/recipe.gcs`; graph names are stable. Classification:

- **D** direct structural translation
- **E** mathematically equivalent within supported operators
- **A** approximation using supported operators
- **P** partial translation
- **U** unsupported

| Target | Primary source | Class | Source structure retained | Important differences |
|---|---|---|---|---|
| steel-brushed | Freeman Steel_01 | P | High-frequency fBm2 grain, low-frequency mottling, fine pitting, colorize, normal | OpenKTG Noise is not fBm2; `smooth_curvature`/`quantize`/multi-input blend are absent; direction is approximated by transform |
| aluminium-machined | Material Maker metal_pattern_2 | A | Repeated pattern scale, perlin/mottling, normal | `pattern` generator is replaced by directional Noise + transform; panel pattern is not reproduced |
| steel-corroded | Freeman Rust_01 | P | Multiple fBm scales, rust colorize, pits/cell mask, warp, normal | Rust masks are mixed through available multiply/screen; no per-channel masks or step thresholds |
| paint-worn | Freeman Paint_01 | P | Paint base, fine noise, grunge/cell variation, normal | `fill`/`bevel`/`tones_step` are unavailable; no hard chipped paint edges |
| floor-industrial | Material Maker floor2 | A | Bricks/plate structure, perlin wear, normal | `bricks` is replaced by a GlowRect plate grid; no brick mortar/bevel equation |
| bulkhead-recessed | Material Maker metal_pattern | P | Repeated panels, grunge, normal/bump | GlowRect recesses replace Perlin/colorize panel structure; no normal-blend chain |
| door-armoured | Material Maker metal_pattern_3 | P | Repetition, broad gray metal, normal | `pattern`/`uniform`/`blend2` graph is reduced to GlowRect reinforcement + noise |
| vent-grille | Tuxalin patterns + OpenKTG demo | A | Repetition, stairs/pattern intent, normals | No step/threshold operator; grille is a GlowRect slot grid rather than the exact stairs equation |

## Translation rules

1. Use existing OpenKTG operations only; do not modify the engine.
2. Map source multi-octave noise to `noise` with a different frequency/octave
   parameter set; do not claim exact fBm equivalence.
3. Map warp/remap to `distort` and document the reduced control.
4. Map normal-map chains to `normals` + `bump`; retain normal map as auxiliary
   data. Do not claim normal-map shader equivalence.
5. Map panel/pattern/brick structure to `glowrect` because it is the available
   hard-ish repeated structure; document rounded bevels and lack of exact step.
6. Map color gradients to `colourise` low/high; multi-stop source gradients are
   reduced to two stops.
7. Keep source node names/parameters in `references/` and `evidence/inspect-*.txt`.

## Fidelity statement

Successful execution is not visual equivalence. The source previews use a
lighting/PBR sphere; translated previews are flat texture maps. The source
Material Maker graphs could not be rendered because their Godot runtime is not
available; comparisons for those use source graph structure only. The Freeman
comparison is in `evidence/source-vs-translated-freeman.png`.
