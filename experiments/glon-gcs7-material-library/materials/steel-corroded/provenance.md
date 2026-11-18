# steel-corroded provenance

- Original source: Freeman's Library: Rust_01 (Material Maker asset 769), CC0
- Source file: `references/freeman/769.ptex`
- Source preview: `references/previews/freeman-769.png`
- Original author/project: see `references/` provenance files.
- Licence: CC0 for Freeman; MIT for Material Maker examples; MIT for Tuxalin references; public domain for Farbrausch references. No bitmaps are runtime dependencies.
- Translation class: approximation / partial; see `TRANSLATIONS.md`.
- Translation summary: Partial: multiple fBm graphs -> Noise layers, Cells pitting, CoordRemap warp, Colorize rust.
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
  GCS_CONFIG=materials/steel-corroded/recipe.gcs "$GCS6_BIN" --shots evidence/material-steel-corroded
```

Recipe hash and measured resources are in `metadata.json` / `materials/catalogue.json`.
