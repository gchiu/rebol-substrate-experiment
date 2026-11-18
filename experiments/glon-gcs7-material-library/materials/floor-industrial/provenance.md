# floor-industrial provenance

- Original source: Material Maker example floor2.ptex (MIT)
- Source file: `references/material-maker-examples/floor2.ptex`
- Source preview: `not available`
- Original author/project: see `references/` provenance files.
- Licence: CC0 for Freeman; MIT for Material Maker examples; MIT for Tuxalin references; public domain for Farbrausch references. No bitmaps are runtime dependencies.
- Translation class: approximation / partial; see `TRANSLATIONS.md`.
- Translation summary: Approximation: Bricks/Perlin/Normal graph -> GlowRect plate grid + Noise wear + Normals/Bump.
- Approved limitations: Approximate translation; see provenance and missing-operator report.

## Translation

The target recipe uses only the frozen GCS-6 OpenKTG vocabulary. Source graph
nodes such as `fbm2`, `warp`, `normal_map2`, `tones_step`, `bevel`, `bricks` and
`pattern` cannot be represented exactly; the target substitutes Noise, Cells,
GlowRect, CoordMatrixTransform, CoordRemap, Colorize, Normals and Bump. The
normal graph is derived from the height subset and is auxiliary data, not a
runtime shader.

## Reproduction

```sh
GCS6_BIN=/mnt/d/repos/glon-worktrees/glon-gcs6-openktg/experiments/glon-gcs6-openktg/build/glon-gcs6 \
  GCS_CONFIG=materials/floor-industrial/recipe.gcs "$GCS6_BIN" --shots evidence/material-floor-industrial
```

Recipe hash and measured resources are in `metadata.json` / `materials/catalogue.json`.
