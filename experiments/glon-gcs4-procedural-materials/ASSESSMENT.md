# GCS-4 assessment

## Result

**Complete.** Three bounded procedural material families are generated and
cached by the raylib host and assigned through scene configuration in the
existing single-room and multi-room scenes. A post-freeze alternate room with
new recipes loaded using the unchanged executable and Glon source.

## Rendering path

GCS-3 draws flat-coloured cubes/planes through raylib. GCS-4 keeps that geometry
and substitutes a textured `Mesh` path for selected surfaces:
`GenMeshCube` + per-surface texture material + `DrawMesh`. Textures are
generated from compact recipes on CPU into 256×256 RGBA images, cached, then
uploaded once after the raylib context exists. No shader, graphics framework or
per-frame generator was added.

## Material families and format

- Brushed metal: base, grain direction/frequency, noise strength, seed,
  scratches.
- Floor plate: base, plate size, seam, wear, seed.
- Control panel: base, grid, indicator colour/density, glow, seed.
- `material` and `surface` records extend `scene.gcs`; see
  `MATERIAL-FORMAT.md`.
- Material assignment is rendering-only; collision and Glon component state are
  unchanged.

## Determinism and cache

`--material-test` on `scene-material-test.gcs`:

- materials=4, cache=3, hits=1, misses=3; duplicate recipe shares texture.
- pixel hashes: id0 `a3031153`, id1 `d6cd7614`, id2 `1ab09b52`.
- 3 × 262,144 bytes CPU + estimated GPU = 786,432 bytes.
- prepare ~3.4 ms, generation ~2.5 ms; repeated generation hash identical.
- Different seed/parameters produce different hashes (`1a095f83`, `c243ff3e`).
- Out-of-range, duplicate, invalid references, unsupported types and malformed
  records are rejected.
- Materials are cleaned up on scene unload/reload.

Cross-platform pixel identity is not claimed; determinism is verified in this
Linux/raylib build.

## No-code acceptance

Frozen immediately before creating `scene-material-accept.gcs`:

- executable `665ef1448192c0bdfeb8717342ebc1e4220af40ed77762003057fd2761c9ea67`
- host C `11b835ce336a61f856309567d354de61f4e249210d15c26528db5b84399f725b`
- `host-components.glon` `7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030`

The new warm industrial lab used new recipes/colours; material hashes
`efca6272`, `eecd68f8`, `0a0b7fc4`; `MATERIAL PASSED`; hashes remained
identical. Screenshots: `evidence/acceptance-material/`.

## Visual evidence

- `evidence/baseline-gcs3/medical-flat.png` — untextured baseline.
- `evidence/medical/00-initial.png`, `01-switch0`, `03-door-open`,
  `04-reloaded`, `10-wall-close`, `11-floor-close`, `12-panel-close`.
- `evidence/control/` — dark industrial materials and panels.
- `evidence/multiroom/` — complete procedural multi-room scene.
- `evidence/acceptance-material/` — post-freeze alternate room.

Visual weaknesses: procedural patterns are visibly repetitive/noisy at close
range; texture is stretched over long wall faces; lighting is flat (emissive
panels are bright colours, not real lights); no parallax/normal maps; aliasing
at plate seams. The materials demonstrate deterministic, compact content, not
photorealistic surface quality.

## Performance

Same scene geometry as GCS-3; medians of five runs:

| Scene | Avg | p95 | Glon | Draw | Scene load | Loader |
|---|---:|---:|---:|---:|---:|---:|
| GCS-3 medical flat | 12.929 ms | 18.477 ms | 1.536 ms | 11.391 ms | 17.451 ms | 43,316 |
| GCS-4 medical textured | 13.641 ms | 19.804 ms | 1.863 ms | 11.752 ms | 21.939 ms | 43,316 |
| GCS-4 multi-room textured | 11.624 ms | 17.504 ms | 0.607 ms | 11.021 ms | 23.726 ms | 43,316 |

Material generation is startup-only; steady-state frame difference is about
0.7 ms in this run and is not a performance improvement claim. Executable size
1,745,880 bytes vs GCS-3 1,736,600 bytes (~9.3 KB / 0.54% increase). Texture
cache: 262,144 bytes per 256² RGBA recipe; 786,432 CPU bytes for the 3-texture
test; GPU estimate equal by dimensions. Config files grow by ~500 bytes.

## Windows

Raylib/material code is portable C + raylib CPU image/texture APIs; no platform
APIs are used by the generator. Windows build still lacks an x86_64-windows-gnu
raylib/DLL and OpenGL/GLFW dependency set. No Windows build or graphical
execution was attempted; no claim of cross-platform pixel identity.

## Limitations / next decisions

- Texture resolution fixed 256; no mipmaps/filtering tuning or repeat-aware UVs.
- Flat colour/emissive approximation; no real dynamic lights or shaders.
- Visible repetition/noise and stretched wall UVs.
- Materials global per scene, not per material group/room.
- No animated/state-dependent materials.
- No Windows build or physical acceptance.

No push, merge, tag, release or deployment.
