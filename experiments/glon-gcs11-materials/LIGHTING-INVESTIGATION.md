# Environmental lighting — bounded experiment and generated-lighting research

**Status:** bounded cargo-bay lighting experiment implemented and verified.
No PBR/deferred renderer, general lighting framework or full lighting-probe
system was added.

## What the renderer actually calculates

The GCS-11 world is drawn with raylib immediate-mode geometry and the default
unlit shader. There is no per-pixel scene light in the stock shader. The host
computes a colour per vertex on the CPU:

- clear rooms use the accepted two/three ceiling point lights, ambient
  `0.64/0.63/0.60`, and a simple vertical fill;
- corridors use their own ceiling point lights and the same clear falloff;
- the cargo room uses palette 3 plus the industrial profile;
- unshaded geometry (`OR_SCREEN`, `OR_LIGHT`, hazard accents) bypasses shading;
- the imported comparison console uses raylib's default model shader and is not
  integrated into the room light field.

The previous cargo bay therefore had the same uniform ambient/point-light
recipe as a clean room. Its flatness came from both the shared material palette
and the lack of local contrast, not from a missing PBR shader alone.

## Bounded experiment

Implemented only for palette 3 with `GCS11_INDUSTRIAL_LIGHTING=1`:

- ambient reduced to `0.32/0.34/0.38`;
- four Glon-placed type-15 industrial-light objects become actual point lights;
  their position, scale and finish-selected colour come from the object record;
- specular term `0.16` gives directional highlights on metallic faces;
- a 12×12 per-room floor grid gives the deck enough vertices for light falloff
  and contact shadows;
- 17 solid cargo objects contribute ray/AABB occluders; shaded points under
  racks and machinery are darkened;
- the four fixture diffusers remain geometry that merely looks emissive; the
  lighting comes from the point lights, not the diffuser colour;
- generic ceiling strips are skipped only when palette 3 has fixture lights;
- clean rooms and corridors keep the accepted path and appearance.

The fallback for a palette-3 room without type-15 fixtures is the old two/three
point-light layout. No cargo coordinates, object IDs or room IDs are hardcoded.
The light profile is a reusable palette-3 environment choice; light placement
and configuration remain Glon object data.

### Render-order note

The industrial surfaces are rendered after clean rooms/objects so the expanded
palette cannot alter the accepted clean rendering state. This is a generic
palette-3 ordering rule, not a cargo-specific special case.

## Four-state evidence

| State | Flags | Purpose |
|---|---|---|
| Accepted baseline | accepted commit evidence | Reference cargo bay. |
| Materials only | `GCS11_INDUSTRIAL_LIGHTING=0` | Isolates the three added graphs/tint. |
| Lighting only | `GCS11_INDUSTRIAL_MATERIALS=0` | Isolates the industrial light profile and floor grid on the old palette. |
| Combined | defaults | Final cargo bay. |

Images use identical cameras (`15`, `22`–`33` cargo views). The combined state
shows localized fixture light, brighter deck plates, darker rack/machinery
undersides, steel highlights, amber/green indicators and a strong contrast with
the bright clean doorway visible in `32-cargo-indicator.png`.

## Measurements

- Four actual fixture lights, `fixture_lights=4`, `occluders=17`.
- `LIGHTING_PROFILE` reports `floor_grid=12x12`, ambient
  `0.32,0.34,0.38`, specular `0.16`.
- Linux 600-frame combined: 15.595 ms / 64.1 FPS stationary, 15.994 ms / 62.5
  FPS traversal; 1,791 boxes, 21,944 triangles, 885 object parts.
- Windows 600-frame combined: 6.955 ms / 143.8 FPS stationary, 7.129 ms /
  140.3 FPS traversal; same geometry counts.
- Accepted baseline: 6.736 ms / 148.5 FPS stationary, 6.524 ms / 153.3 FPS
  traversal, 1,796 boxes, 21,728 triangles. The lighting adds CPU vertex work
  and a small floor grid; it removes some generic strip geometry.
- No additional shader; no GPU draw-call instrumentation.

## Generated lighting research (deferred)

The 64 KB shooter generates lighting probes at level startup instead of storing
lightmaps. For Glon:

- **Geometry sufficiency:** the 7-room architecture plus solid object AABBs is
  sufficient for coarse visibility/occlusion queries. It is not sufficient for
  fine contact shadows or curved-surface occlusion without more source geometry.
- **Small generated field:** a coarse 3D field (or per-room floor/wall probe
  lattice) could improve bounce/fill and remove the hand-placed fill lights. A
  low-resolution field is plausible; a full probe-volume renderer is not.
- **Storage:** a coarse field is small in bytes relative to textures but costs
  construction time and a lookup table. A 12×12 floor grid is already a
  bounded step in that direction; a full 3D field would need a separate budget.
- **Shader requirement:** per-pixel probe interpolation requires a custom shader
  or precomputed per-vertex coefficients. The current stock shader cannot do it.
- **Constrained devices:** a coarse field is more attractive than per-pixel
  lighting or large lightmaps, but the CPU construction and lookup cost must be
  measured on the target.
- **Moving lights/objects:** the current experiment rebuilds occluders and
  shades per frame, so moving lights/objects work at CPU cost. A baked probe
  field would need invalidation/rebuild zones or dynamic secondary lighting.
- **Glon authority:** Glon can place fixtures and define environment profiles;
  a future generic `light` descriptor (position, colour, radius, intensity,
  falloff) would be the natural interface. The current milestone deliberately
  reuses type-15 object fixtures and palette-3 configuration rather than adding
  a new descriptor/parser.

No full probe system was implemented. If pursued, the proposed next experiment
is a coarse, per-room probe lattice with a custom raylib vertex/fragment shader,
measured against the current CPU vertex path and the 64 KB reference.

## Limitations

- No PBR, shadow maps, deferred rendering or screen-space effects.
- No bounce lighting; ambient is still a constant fill.
- Occlusion is ray/AABB only and self-skip is approximate.
- The floor grid is a bounded per-room lighting mesh, not a general probe field.
- The imported console is not integrated with the room light field.
- Clean rooms preserve the accepted render path; only cargo-visible regions in
  doorway views change.

Evidence: `evidence/industrial-lighting/` and
`evidence/windows-industrial-materials-lighting/`.
