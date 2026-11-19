# GCS-12 resource interface (Phase B1)

## Shape of the interface

A material is selected in Glon scene text. Two providers now share the material
and surface vocabulary:

```text
# OpenKTG procedural provider
material 11 type=openktg graph=func-machinery-face repeat=1.8

# Imported image provider
material 16 type=image file=experiments/glon-gcs12-functional-textures/assets/quod/quod-machinery.png repeat=1.8

# Per-palette material selection (application data, not C)
palette 4 wall=11 panel=11 ceiling=11 floor=12 door=13 trim=14 vent=14 \
  bed=15 machinery=16 rack=17 control=15 container=18 hazard=19 \
  lighting=industrial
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
- Inputs are decoded to RGBA. Alpha is preserved; the alpha-bearing 31x49
  indicator was loaded in the resource test. Display geometry is opaque, so
  alpha cut-outs are not composited into a new surface mask yet.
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

Texture coordinates remain the existing normalized box/face UVs. `repeat` is
the existing per-material UV scale. Non-square textures are accepted but are
currently stretched into the same normalized face UVs; there is no dedicated
aspect-ratio/fit policy. The floor's 192x128 texture is intentionally repeated
and shows this limitation.

## Compatibility and limits

- Existing OpenKTG graphs, materials, palettes, surfaces and object finishes
  remain valid.
- The GCS-12 experiment raises the material and OpenKTG graph capacity for the
  combined B scene (11 GCS-11 + 8 functional graphs). This is an experiment
  setting, not an increase to the Glon managed memory map.
- There is no general texture editor, no PBR channel set, no normal-map binding
  in the display path, no emissive texture channel and no alpha-mask
  composition. Those remain separate decisions.
- Imported images are application-selected resources. The host is a generic
  loader/renderer, not a spaceship-specific asset mapper.
