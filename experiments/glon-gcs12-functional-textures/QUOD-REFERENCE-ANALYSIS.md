# QUOD texture archive — technical analysis

**Source:** `C:\Users\anon_\Downloads\QUOD_textures.zip`
**Archive:** 642,963 bytes, SHA-256
`e255c370af6329c2d87a72113b057d805e09d5addc61592811d8db7342530e9f`
**Analysis date:** 2026-11-19
**Status:** reference analysis plus incorporated CC0 resources in Phase B1.
The official CC0 1.0 licence was verified on 2026-11-19. Selected textures are
copied to `assets/quod/` and into the Windows bay demonstration; see
`LICENSING-PROVENANCE.md` and `assets/quod/PROVENANCE.md`. This supersedes the
earlier Phase A assumption that no QUOD image could be incorporated. The CC0
permission covers the released textures only, not QUOD source code, music,
models, levels or other assets.

The supplied archive was accessible and contains 88 PNG files under
`textures/` (637,084 bytes uncompressed). A contact sheet was generated at
`/tmp/quod-analysis/contact-sheet.png` outside the repository for visual
inspection only. This document records observations, not original procedural
source, which the archive does not include.

## Observable properties

### Dimensions

| Size | Count |
|---|---:|
| 64×64 | 29 |
| 128×128 | 21 |
| 128×64 | 5 |
| 64×32 | 4 |
| 32×32 | 3 |
| other rectangular/small | 26 |

The set is deliberately multi-resolution: 16×64/64×16 strips, 8×32/32×8
strips, 14×128/128×14 hazard bands, 32×48 control panels, 128×64 machinery
faces, 192×112 and 192×192 hero signs, and tiny 16×16/27×13 decals. Only about
one third are 128². Most are not square.

### Colour and alpha

- Dominant palettes: tan/olive/ochre bulkheads and crates; dark blue-grey
  machinery and racks; green/red/amber indicators; yellow/black hazard bands;
  cyan/white emissive strips.
- 47 files are RGBA, 40 indexed/palette, 1 luminance. 87 files contain at least
  one non-opaque pixel; several are alpha cut-outs (thin strips, keypads, signs).
- Colours are locally restrained; bright hues are reserved for indicators,
  warning marks, screens and small accents.

### Repeated visual grammar

- Rounded rectangular panel fields with a dark inset and a lighter raised border.
- One or two nested frames, often with fastener dots near corners.
- Repeated module grids for racks, keypads and vent banks.
- Horizontal or vertical slats with a low/high edge pair that reads as a bevel.
- Small LED/button clusters (green, red, amber) against near-black housings.
- Hazard bands use high-contrast diagonal yellow/black, usually as a separate
  strip texture rather than painted across a larger panel.
- Machinery faces often combine a dark chassis, one or more light panels,
  pipe/cable clusters and a small indicator.
- Hero signs/logos and illustrative decals are separate assets, not generic
  tiling surfaces.

## Category observations

| Category | Representative assets | Observable character |
|---|---|---|
| Wall panels/bulkheads | `tex8`, `tex9`, `tex18`, `tex84`, `tex182`, `tex188`, `tex238`, `tex251`, `tex252` | 128² tan/grey plate fields, rounded recesses, corner bolts, framed insets. Some are large door/hatch faces rather than tileable walls. |
| Industrial flooring | `tex12`, `tex90`, `tex39`, `tex244` | Small 64×32 plate/tread pattern, 192×128 ribbed blue floor, mottled green/grey fields. |
| Machinery faces | `tex18`, `tex27`, `tex43`, `tex44`, `tex64`, `tex220`, `tex239`, `tex243` | Dark chassis, pipe/cable clusters, orange/red panels, vents, small controls. |
| Electronic racks/panels | `tex34`, `tex54`, `tex193`, `tex195`, `tex197` | Repeated dark server bays, rows of green/red/blue LEDs, keypads. |
| Control panels | `tex36`, `tex52`, `tex94`, `tex97`, `tex192` | Small grey/black panels with buttons, screens, labels; often alpha-cut. |
| Ventilation | `tex16`, `tex20`, `tex25`, `tex28`, `tex190`, `tex239` | Slats/grilles at 16×64, 64×64 and 128×64; strong dark gaps and bevel edges. |
| Doors/hatches/shutters | `tex82`, `tex93`, `tex97`, `tex182`, `tex221`, `tex230`, `tex231`, `tex241`, `tex247`, `tex248`, `tex251`, `tex252` | Framed plates, handles, inset windows, bolts, warning bands; large hero variants. |
| Cargo containers | `tex89`, `tex91`, `tex92`, `tex93`, `tex94` | Orange/ochre 64² faces with corner reinforcement and framed panels. |
| Cables/conduits | `tex14`, `tex16`, `tex27`, `tex43`, `tex44`, `tex80`, `tex126`, `tex127` | Thin vertical/horizontal strips, pipe bundles, cable runs; some alpha cut-outs. |
| Hazard markings | `tex184`, `tex185`, `tex196`, `tex254` | Diagonal yellow/black bands at 14×128, 128×14, 16×8 and 32×16. |
| Emissive/indicators | `tex186`, `tex187`, `tex192`, `tex193`, `tex195`, `tex197`, `tex239`, `tex243`, `tex247` | White/green strips, keypads, LED rows and orange/white light bars; many small alpha regions. |

## Directly observable versus inferred

**Observed:** small and varied resolutions, non-square strips, alpha cut-outs,
limited palettes, nested frames, inset panels, repeated bolts/LEDs, slats,
hazard bands, distinct hero decals, and reuse of the same panel/vent/indicator
motifs across assets.

**Inferred, not proven:** layered rectangular masks, bevel construction from a
dark base plus light/dark edge bands, fasteners stamped as repeated small
shapes, noise/grain layers, colour modulation, and reuse of sub-elements. The
archive does not expose QUOD's original procedural encoding; no claim is made
about its exact graph/recipe structure.

## Implications for GCS-12

1. Small purpose-specific textures and non-square strips are useful; forcing
   every surface to 256² wastes memory.
2. A functional surface is a composition of frame, inset, fasteners, vents,
   indicators and local shading, not just a base material.
3. Keep geometry for silhouette, major protrusions, handles and collision
   features; use texture composition for repeated relief and small controls.
4. Reserve bright/emissive colour for indicators and signage, not the whole
   surface.
5. Do not redistribute the reference images; derive original recipes and record
   observable/inferred findings.
