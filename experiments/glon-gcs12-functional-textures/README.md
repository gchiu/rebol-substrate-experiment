# GCS-12 — imported functional textures and procedural investigation

**Status:** Phase B1 accepted after manual Windows playtest, subject to final
rendering corrections. The bounded corrections are implemented: independent
UV-axis mapping/crop/tint, reduced wall repetition, control/indicator/light-strip
use, darker trim, and generic unshaded emissive surfaces. Phase B2 is deferred;
the lighting-probe proposal is separate and **not implemented**. Stop for visual
assessment of this correction pass.

Branch: `glon-gcs12-functional-textures`
Base: GCS-11 `d17d655` (`glon-gcs11-materials`)
Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`

GCS-11 remains preserved. This worktree adds a copied experimental host, original
Phase A OpenKTG recipes, selected CC0 QUOD textures and Phase B1 scene/spec/
resource-interface work. No frozen S1, parser, evaluator, GC or managed memory
map file was changed.

## Licensing correction

The official QUOD page was verified as **CC0 1.0 Universal (Public Domain
Dedication)**. The earlier Phase A assumption that QUOD textures could not be
incorporated is corrected. Selected textures are now included under
`assets/quod/` and in the Windows bay package. The permission covers the
released texture collection only, not QUOD source code, music, models or levels.
Voluntary acknowledgement: textures by Daivuk (David St-Louis), QUOD texture
collection, CC0 1.0; no endorsement implied. See `LICENSING-PROVENANCE.md`,
`assets/quod/PROVENANCE.md` and `licenses/CC0-1.0.txt`.

## Phase B1 contents

- Generic `type=image` material provider using raylib image loading, original
  dimensions, trilinear mipmaps, repeat wrap, RGBA/alpha preservation, path-keyed
  sharing and scene-lifetime cleanup.
- Generic `repeat_x` / `repeat_y`, `uv_offset_x` / `uv_offset_y`, `tint` and
  bounded `emissive` material parameters.
- Generic `palette` mapping from Glon scene text to wall/panel/ceiling/floor/
  door/trim/vent/bed plus machinery/rack/control/container/hazard/screen/light/
  indicator roles. No QUOD-specific material logic exists in C.
- Unshaded emissive display/indicator/light surfaces for imported and procedural
  providers. This is appearance only; it does not illuminate surrounding
  geometry.
- `scenes/cargo-quod.gcs`: imported QUOD palette for the existing cargo bay.
- `scenes/cargo-procedural.gcs`: same cargo palette using original Phase A
  OpenKTG functional textures (the B comparison).
- `specs/spaceship-quod.glon`: existing GCS-11 architecture with only cargo
  palette and cargo object finish roles changed. Clean compartments preserved.
- `specs/spaceship-quod-simple.glon`: the same three cargo objects switched to
  simplified draw geometry, with dimensions, placement, orientation and
  collision/power flags preserved.
- Controlled A/B/C screenshots, corrected C/B renders, before/after contact
  sheets and actual Windows-rendered C screenshots under `evidence/comparison/`.
- Resource, comparison, rendering-correction, simplified-geometry, pipeline and
  bounded lighting-probe proposal documents.

See `RESOURCE-INTERFACE.md`, `RENDERING-COMPARISON.md`,
`RENDERING-CORRECTIONS.md`, `SIMPLIFIED-GEOMETRY.md`,
`LIGHTING-PROBE-PROPOSAL.md`, `QUOD-REFERENCE-ANALYSIS.md` and
`OPENKTG-CAPABILITY-AUDIT.md`.

## Phase A prototypes (preserved)

Eight original functional surfaces in `scenes/functional.gcs`, 3x256^2 +
2x128^2 + 3x64^2, retained 966,656 B; resolution experiment
`scenes/resolution.gcs`; texture demo `demo/functional-demo.glon` and previews.

## Build and verify (Linux)

```bash
cd experiments/glon-gcs12-functional-textures/host
GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs12-functional-textures make
cd ..
export GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-gcs12-functional-textures

# Image resources and sharing/alpha test
host/build/glon-gcs11 --material-test scenes/test-image.gcs
host/build/glon-gcs11 --material-test scenes/cargo-quod.gcs

# B procedural determinism
host/build/glon-gcs11 --oktg-test scenes/cargo-procedural.gcs

# C cargo architecture/navigation/objects
GCS9_MATERIALS=$PWD/scenes/cargo-quod.gcs \
  host/build/glon-gcs11 --arch-test specs/spaceship-quod.glon
GCS9_MATERIALS=$PWD/scenes/cargo-quod.gcs \
  host/build/glon-gcs11 --object-test specs/spaceship-quod-simple.glon

# Comparisons (same cameras)
GCS9_MATERIALS=$PWD/scenes/cargo-quod.gcs \
  host/build/glon-gcs11 --arch-shot specs/spaceship-quod.glon evidence/comparison/C
GCS9_MATERIALS=$PWD/scenes/cargo-procedural.gcs \
  host/build/glon-gcs11 --arch-shot specs/spaceship-quod.glon evidence/comparison/B
```

## Windows demonstration

Exact launcher:
`experiments/glon-gcs12-functional-textures/dist/windows/run-gcs12-bay.bat`

No arguments. It starts the existing spaceship with the QUOD cargo palette. The
package is under `dist/windows/bay/` and includes `glon-root`, specs, scenes,
CC0 assets, licence/provenance, raylib/OpenKTG licences and selected comparison
evidence. The Phase A texture demo remains `dist/windows/run-gcs12.bat`.

The corrected package is rebuilt with the no-argument bay launcher. All C
textures load at their native dimensions; actual Windows-rendered C screenshots
are included. **Physical Windows visual assessment of this correction pass
remains pending and is not claimed.**

## Measurements

| Item | Value |
|---|---:|
| QUOD PNG files included | 11 (all used in C) |
| QUOD asset disk bytes | 96,237 |
| C decoded images / CPU | 11 / 426,760 B |
| C total texture bytes | 3,310,344 B |
| B total texture bytes | 3,850,240 B |
| C material prepare (bench) | 155.691 ms |
| B material prepare (bench) | 178.686 ms |
| C bench average / p95 | 20.480 / 25.415 ms, 48.8 FPS (n=180) |
| B bench average / p95 | 21.142 / 27.724 ms, 47.3 FPS (n=180) |
| C / B startup | 777.589 / 720.135 ms |
| Detailed / simple parts | cabinet 9/5, machinery 15/6, console 22/5 |
| Detail / simple scene | 885/855 parts, 1797/1772 boxes, 22,016/21,716 triangles |
| Simple-spec coplanar contacts | 0 |

Resource costs are separated in `RESOURCE-INTERFACE.md`; these are automated
Linux host measurements, not a Windows performance claim.

## Limitations

- C improves recognition of walls, floor, container and rack faces. Corrected
  aspect/repetition/trim and display mapping are applied, but this is not QUOD
  parity: source resolution, gamma, dark machinery and geometry seams remain.
- Emissive is bounded appearance only (unshaded display/indicator/light-strip
  surfaces); it does not illuminate the room. No bloom.
- No normal-map binding, general alpha-mask composition, PBR, probe lighting,
  mesh caching/instancing, animation, audio, Android, Phase C, enemies or combat.
- No substantial OpenKTG extension was implemented. The smallest proposal is a
  directional bevel/inner-bevel and non-square graph dimensions; approval is
  required.
- Simplified geometry is an experiment only; machinery protrusions should be
  retained pending visual assessment.
