# GCS-12 resource interface (Phase B1 + rendering corrections)

## Shape of the interface

A material is selected in Glon scene text. Two providers now share the material
and surface vocabulary:

```text
# OpenKTG procedural provider
material 11 type=openktg graph=func-machinery-face repeat=1.8

# Imported image provider with independent UV axes, crop offset and tint
material 16 type=image file=experiments/glon-gcs12-functional-textures/assets/quod/quod-machinery.png \
  repeat_x=3.2 repeat_y=2.133333 tint=242,244,246 uv_offset_x=0.10 uv_offset_y=0.10

# Bounded emissive material (appearance only; no illumination)
material 15 type=image file=experiments/glon-gcs12-functional-textures/assets/quod/quod-control.png \
  repeat=1.0 emissive=1.0

# Per-palette material selection (application data, not C)
palette 4 wall=11 panel=11 ceiling=11 floor=12 door=13 trim=14 vent=14 \
  bed=15 machinery=16 rack=17 control=15 container=18 hazard=19 \
  screen=15 light=21 indicator=20 lighting=industrial
```

The host resolves a palette to the same active surface/material slots used by
OpenKTG. Object finishes continue to use `OR_BODY`, `OR_TRIM` and `OR_ACCENT`;
the added roles `machinery`, `rack`, `control`, `container` and `hazard` are
also selected by Glon palette data. There is no QUOD-specific branch in C: the
host sees a path, a repeat value and generic role names.

## Imported image handling

- Uses raylib `LoadImage`, `LoadTextureFromImage`, `GenTextureMipmaps` and
  `SetTextureFilter(TEXTURE_FILTER_TRILINEAR)`; wrap is repeat.
- Original image dimensions are retained. The cargo demonstration includes
  192x128 floor and 14x128 hazard textures as well as square assets.
- Inputs are decoded to RGBA. Alpha is preserved; the 31x49 indicator and 11x89
  light strip are used on unshaded emissive surfaces. General alpha-mask
  composition across lit geometry is not implemented.
- Images are keyed by resolved path. Three image materials using two paths
  produce two decoded images; objects and surfaces share the same GPU texture.
- CPU decoded cost is `width * height * 4`; disk cost is the compressed PNG.
  GPU base upload is the same RGBA size; trilinear mipmaps add roughly one
  third. No duplicate upload per object.
- Lifetime is the material scene: `image_prepare` loads, `image_upload_all`
  uploads, and `material_cleanup` unloads images and textures.
- Relative paths resolve against `GLON_ROOT`. The package includes a
  `glon-root` tree that matches those paths.

## Texture coordinates and material selection

Texture coordinates remain the existing box/face UVs, but each material can
specify independent `repeat_x` / `repeat_y` and a bounded `uv_offset_x` /
`uv_offset_y`. Missing axes fall back to `repeat`. The cargo floor uses
`repeat_x=3.2`, `repeat_y=2.133333` so its 192x128 source keeps its 3:2 aspect;
the wall uses a low repeat plus a 0.10 offset to avoid repeating the source
texture's border columns. `tint=r,g,b` modulates a surface without rewriting the
image. Glon scene data chooses all values; C exposes only generic parameters.

Material roles now include `screen`, `light` and `indicator` in addition to the
architectural and equipment roles. The object finish map decides which display,
indicator or light-strip parts use them. An emissive surface is drawn unshaded
with its source texture; this is visual emission only, not surrounding
illumination.

The same parameters work for `type=image` and OpenKTG materials. The B scene
uses procedural control/indicator graphs as emissive sources.


## Compatibility and limits

- Existing OpenKTG graphs, materials, palettes, surfaces and object finishes
  remain valid.
- The GCS-12 experiment raises the material and OpenKTG graph capacity for the
  combined B scene (11 GCS-11 + 8 functional graphs). This is an experiment
  setting, not an increase to the Glon managed memory map.
- There is no general texture editor, no PBR channel set, no normal-map binding
  in the display path and no general alpha-mask composition. Emissive is a
  bounded unshaded material channel, not illumination, bloom or a probe system.
- Imported images are application-selected resources. The host is a generic
  loader/renderer, not a spaceship-specific asset mapper.
