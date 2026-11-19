# GCS-12 — procedural functional surface library

**Status:** Phase A prototypes, capability audit, resolution experiment and
Windows texture demo implemented. Phase B geometry-versus-texture comparisons
are **not started**; stop for visual assessment.

Branch: `glon-gcs12-functional-textures`
Base: GCS-11 `d17d655` (`glon-gcs11-materials`)
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

This is a separate experimental track. The GCS-11 worktree/implementation is
preserved; GCS-12 only adds a copied experimental host, original OpenKTG
recipes, previews and a small Windows texture demo. No GCS-11 scene, spec,
object or architecture file was changed in this worktree.

## What Phase A contains

- Eight original functional surface recipes:
  reinforced bulkhead, machinery face, equipment rack, control panel, cargo
  container, maintenance hatch, vent shutter and indicator panel.
- Mixed resolutions: 256² for three hero surfaces, 128² for two, 64² for three.
- Retained OpenKTG: **966,656 B** (33.5% of the GCS-11 2,883,584 B baseline).
- A 32/64/128/256 resolution experiment for bulkhead/control panel:
  **696,320 B** for eight variants.
- A Windows texture demo showing previews on simple cubes.
- Reference-only QUOD analysis; no QUOD image is packaged or committed.

See `QUOD-REFERENCE-ANALYSIS.md`, `OPENKTG-CAPABILITY-AUDIT.md`,
`FUNCTIONAL-SURFACES.md` and `materials/catalogue.json`.

## Scenes and previews

- `scenes/functional.gcs`: eight functional graphs + material bindings.
- `scenes/resolution.gcs`: bulkhead/control panel at 32/64/128/256.
- `materials/previews/`: generated native-size previews and contact sheet.
- `evidence/resolution/`: 1:1 native comparison and enlarged comparison.
- `evidence/demo/`: Linux demo grid/close-up and Windows-rendered grid/close-up.

The original QUOD archive was analysed outside the repository at
`C:\Users\anon_\Downloads\QUOD_textures.zip`; its contact sheet was generated in
`/tmp/quod-analysis/` and is not distributed.

## Build and run (Linux)

The experimental host is a copy of the GCS-11 host with a bounded adapter
resolution extension (32/64/128/256 square). Build:

```bash
cd experiments/glon-gcs12-functional-textures/host
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs12-functional-textures make
```

Generate previews:

```bash
cd experiments/glon-gcs12-functional-textures
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs12-functional-textures \
  host/build/glon-gcs11 --oktg-test scenes/functional.gcs
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs12-functional-textures \
  host/build/glon-gcs11 --oktg-dump scenes/functional.gcs materials/previews
```

Texture demo:

```bash
./host/build/functional-demo --manifest demo/functional-demo.glon
./host/build/functional-demo --manifest demo/functional-demo.glon --shot evidence/demo
```

## Windows demonstration

Launcher:
`experiments/glon-gcs12-functional-textures/dist/windows/run-gcs12.bat`

The packaged demo includes:
- `glon-gcs12-demo.exe`
- `demo/functional-demo.glon`
- `demo/previews/oktg-func-*.png`
- `demo/contact-sheet.png`
- `demo/examples-grid.png`, `demo/examples-closeup.png`
- `demo/scenes/functional.gcs`, `demo/scenes/resolution.gcs`
- `demo/catalogue.json`
- raylib licence/readme

The runtime demo needs only the manifest and preview PNGs. The scene graphs and
catalogue are packaged for reproducibility/inspection; it does not require
architecture specs, object specs or imported models because it renders simple
cubes, not the GCS-11 world.

The no-argument launcher was run through Windows interop; all eight textures
loaded and Windows-rendered grid/close-up screenshots were captured. Physical
Windows visual assessment is pending and not claimed.

## Measurements

- `--oktg-test` Linux: prepare 66.5 ms, generation 66.1 ms, final 966,656 B,
  peak 2,101,248 B, scratch 384 B; repeated identical.
- Windows: prepare 58.7 ms, generation 58.4 ms, final 966,656 B; repeated
  identical. Cross-platform hashes differ (platform floating point).
- Resolution scene Linux 60.9/60.0 ms; Windows 47.4/47.3 ms; 696,320 B.
- Recipes: 8,899 B text total; 9–19 nodes each.
- Retained GPU upload uses the same RGBA dimensions; mipmap overhead is not
  instrumented. No imported model texture is used by this track.

## Limitations

- Phase B has not started; no object geometry simplification or comparison was
  performed.
- No true bevel/inner bevel, multi-stop colour ramp, mirror, subgraph reference,
  non-square texture, alpha-mask composition or emissive texture channel.
- Fasteners/LEDs are repeated glowrect grids; `cells` is too broad for discrete
  screws.
- Bulkhead/hatch prototypes are bright; rack modules are subtler than the QUOD
  reference. These are first-pass surfaces for assessment.
- No PBR, probe lighting, mesh caching/instancing, animation, audio, Android,
  Phase C, enemies or combat. No QUOD assets are redistributed.
