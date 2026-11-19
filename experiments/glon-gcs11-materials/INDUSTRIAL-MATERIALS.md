# Industrial material palette — expanded OpenKTG catalogue

**Status:** implemented and automatically verified. The approved budget is now
eleven 256×256 RGBA display graphs (2,883,584 B = 2.75 MiB). No auxiliary normal
graph is loaded; the imported Kenney console texture remains separate.

## Selection

The three added graphs are reused verbatim from the accepted GCS-7 library:

| Graph | Role in palette 3 | Why |
|---|---|---|
| `bulkhead-recessed` | wall, panel, ceiling | Recessed plate field with seams and rivet-like detail; industrial bulkheads without baked grime. |
| `floor-industrial` | floor | Bevelled plate decking with controlled wear; replaces the clean non-slip field under the cargo grid. |
| `steel-brushed` | door, trim, structural detail | Directional machined grain for ribs, beams, light housings, pipe brackets and door frames. |

The existing eight graphs remain loaded and unchanged. Palette 3 maps:

| Palette | wall | panel | ceiling | floor | door | trim | vent |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 clean off-white | 0 | 1 | 4 | 3 | 7 | 5 | 6 |
| 1 clean light-grey | 1 | 0 | 4 | 3 | 7 | 5 | 6 |
| 2 clean cool-grey | 2 | 2 | 4 | 3 | 7 | 5 | 6 |
| 3 industrial (expanded) | 8 | 8 | 8 | 9 | 10 | 10 | 6 |
| 3 industrial (8-graph comparison) | 7 | 5 | 7 | 3 | 7 | 5 | 6 |

The palette id is Glon data. The native host owns the palette-to-material
binding and texture generation; there is no cargo-specific C assignment.

## 64 KB shooter techniques

The external reference is `daivuk-64kb-shooter-techniques.md`. It is an
engineering reference supplied by the owner, not a Glon milestone; the 64 KB
executable constraint is not adopted.

| Technique | Status in this milestone |
|---|---|
| Layered procedural textures | Reused: the three GCS-7 graphs combine flat/noise/cells/glowrect/glyph/normals/blur/colourise layers. |
| Recessed rectangular panels | Reused: `bulkhead-recessed` and `floor-industrial` build panel fields with GlowRect; geometry adds the large wall bays. |
| Repeated ventilation details | Reused: `vent-grille` already covers wall vents and ribbed container/rack bodies. |
| Directional surface variation | Reused: anisotropic transform + fine noise in `steel-brushed`. |
| Restrained metallic noise | Reused: low-amplitude noise and `cells` pitting; no corrosion or heavy weathering. |
| Fasteners and screw sockets | Partial: `cells`, glyph seams and bevel-like panel edges suggest fasteners; there is no dedicated fastener/socket operator. |
| Bevels and inner bevels | Not directly supported: GlowRect edges + normals approximate relief; a true bevel/inner-bevel operator would require a graph-engine extension and was not attempted. |
| Emissive texture regions | Not implemented: emission is unshaded geometry (`OR_SCREEN`, `OR_LIGHT`); OpenKTG graphs expose colour only. |
| Reusable construction operations | Reused: all three display graphs are the accepted GCS-7 recipes; no duplicated images or bespoke cargo graph. |

The graphs avoid baked shadows and artificial weathering. Plate/rib repetition
is functional panel structure, not a decorative overlay. True bevels, screw
sockets and emissive texture masks remain documented gaps; see
`../glon-gcs7-material-library/MISSING-OPERATORS.md`.

## Measured resource use

- Unique material graphs: **11** (8 existing + 3 reused GCS-7 display graphs).
- Added graph-definition text: **2,422 B** for the three graph blocks
  (`bulkhead-recessed` 731 B, `floor-industrial` 827 B, `steel-brushed` 864 B).
- Retained OpenKTG textures: **2,883,584 B** (11 × 262,144 B).
- Imported Kenney console texture: **1,048,580 B** separately.
- Total retained texture bytes: **3,932,164 B**.
- Material preparation/generation (Linux, `--oktg-test`): prepare **97.746 ms**,
  generation **97.100 ms**, peak intermediate **2,101,248 B**, scratch **4,096 B**.
- Per-graph retained bytes: **262,144 B**; no graph exceeded the 786,432 B
  additional budget.
- No shader was added. No normal maps are bound.

## Limitations

- The new materials are display graphs only; the GCS-7 auxiliary normal graphs
  are not loaded and the host has no normal-map binding.
- OpenKTG still lacks a dedicated bevel/inner-bevel, fastener/socket, mirror/
  decal and emissive-region operator. The three graphs approximate recesses and
  fasteners with GlowRect, glyph and cells nodes.
- The cargo floor applies a host palette tint (148,160,172) to the shared deck
  texture so the lighting contrast reads correctly; this is a palette
  application choice, not baked lighting.
- Clean palettes 0–2 keep their accepted graphs and flat floor treatment.
- No extra object catalogue expansion was made for this materials milestone.

Evidence: `evidence/industrial-lighting/` and `evidence/windows-industrial-materials-lighting/`.
