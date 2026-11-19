# Controlled rendering comparison

**Status:** the Phase B1 comparison below is historical. The accepted rendering
corrections are applied in `C-corrected/`, `B-corrected/` and
`C-simple-corrected/`; see `C-correction-before-after.png` and
`RENDERING-CORRECTIONS.md`. The corrected C floor uses independent axis UVs,
the wall uses a cropped low-repeat plate, control/indicator textures are used on
emissive surfaces, and the structural trim is dark. Physical Windows visual
assessment is still pending.

## Camera and configuration

The comparison uses the existing cargo-bay camera positions and the same
renderer, projection, ambient/directional setup and industrial lighting profile.
The images are in `evidence/comparison/`:

- `A/15-cargo-objects.png`, `A/23-cargo-machinery.png`, `A/32-cargo-indicator.png`
  — accepted GCS-11 baseline (`d17d655`).
- `B/...` — GCS-12 procedural functional palette, 84 objects.
- `C/...` — imported QUOD palette, 84 objects.
- `A-B-C-contact-sheet.png` — side-by-side view.
- `windows/C/` — actual Windows-rendered C images from the packaged host.

A/B/C use the same cameras. A is the accepted GCS-11 evidence. B and C use the
GCS-12 cargo spec; that spec changes cargo object finish roles to expose
machinery/rack/control/container faces, so A-to-B/C includes a finish-role
change, not only texture content. B-to-C is the controlled texture-provider
comparison: same geometry, cameras, object records, lighting and palette id.

## Visual result

- **C is materially more legible than A or B on walls, floor and cargo
  containers.** The tan bulkhead panels, blue ribbed floor and orange container
  faces read as equipment immediately. Racks and machinery show separate
  server/pipe details rather than a repeated generated motif.
- **B is brighter and flatter.** Its functional recipes remain useful compact
  stand-ins, but the pale/orange palette and repeated rounded panels still read
  as a texture atlas rather than an assembled machine.
- **C is not yet QUOD parity.** The 192x128 floor is stretched/repeated at a
  scale that exposes its source aspect; the wall plate repeats visibly; the
  hazard texture is not mapped to the flat hazard markers; the control and
  indicator textures are under-used. Some C machinery/rack faces are very dark
  in the cargo lighting.
- **Texture scale and orientation** are the main remaining problems, not a
  wholesale renderer failure. A specific surface-to-face mapping pass is still
  needed.

## Pipeline investigation

No new lighting engine was introduced. The following were checked:

- **Filtering/mipmaps:** imported images use trilinear filtering, generated
  mipmaps and repeat wrap, matching the OpenKTG path.
- **Colour space/gamma:** raylib RGBA upload is not converted to a linear
  working space. QUOD textures (authored as sRGB) are sampled and multiplied by
  the existing lighting/tint values. This is the largest plausible cause of the
  dark/muddy machinery faces.
- **Vertex tint:** new object finishes use near-neutral body/trim/accent tints.
  Architecture surfaces still use hard-coded wall/trim/panel base colours, so
  imported wall textures are modulated by those colours. This explains some of
  the tan/brown cast.
- **UVs:** existing normalized box/face UVs; `repeat` is the only scale control.
  Non-square textures are stretched, and the wall texture is visibly tiled.
- **Normals:** no normal map is bound; the imported images provide baked-looking
  detail only. Surface relief remains geometry/lighting.
- **Emission:** no emissive texture channel. Screens and indicator lights remain
  unshaded geometry, so dark QUOD panels do not self-illuminate.
- **Ambient/directional shading:** unchanged. C's bright walls/floor and dark
  machinery are partly the source images' own baked shading, not a lighting
  change.

A gamma/sRGB working-space or tint-neutralisation pass is justified after visual
assessment. It was not implemented here because it would change the rendering
behaviour and should be a separate, measured decision.

## Caveats

These are automated renders, not a physical Windows visual acceptance. The
Windows launcher was run with no arguments under Windows interop and loaded all
C textures at their native sizes; a physical visual assessment is still
required. The simplified comparison is separate and does not alter the A/B/C
images above.

## Correction-pass result

Identical B1/C cameras (`15`, `23`, `32`) are preserved in the before/after
contact sheet. At those cameras:

- the floor keeps its 3:2 source aspect through independent UV axes;
- the wall no longer tiles a framed panel at high frequency; its texture-frame
  duplication is removed, while real geometry seams remain;
- structural ribs and trim use the darker trim material;
- the console display shows the imported control texture instead of a flat cyan
  rectangle; powered-off parts dim, but no surrounding light is cast;
- lighting strips/indicators use bounded unshaded emissive materials.

C remains the preferred provider. The remaining limitations are low texture
resolution, no sRGB/linear correction, no normal or PBR channels, and the
deliberately separate unapproved probe proposal. B is retained as the
procedural-provider comparison and as evidence that emissive materials work
without imported images.
