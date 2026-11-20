# GCS-13 startup-generated environmental lighting — experiment record

Baseline: GCS-12 accepted commit `475612a`. Branch/worktree:
`glon-gcs13-lighting-probes`. No GCS-12 changes, no frozen S1/parser/evaluator/
GC changes, no memory-map enlargement, no object or architecture expansion, no
Android work and no texture research.

## Scope and controls

- Test room: existing 10x10x4.2 m cargo bay (`room=5`).
- Glon scene directive: `probes enabled=1 room=5 nx=16 ny=12 nz=6 rays=4
  bounces=4 intensity=0.25`.
- Lattice: 16 x 12 x 6 = 1,152 probes. Spacing is approximately
  x=0.637 m, y=0.415 m, z=1.912 m (interior margin 0.22 m; actual room
  height from the built architecture).
- Four primary directions, up to four bounces. Invalid probes (inside object
  AABBs) are marked invalid and skipped: actual valid probes 1,040; actual
  ray evaluations 16,640 (not the nominal 18,432).
- Retained field: `ProbeField` size 10,352 B on Linux / 10,344 B on Windows;
  payload for the configured field is 5 B/probe (RGB indirect + AO + valid) =
  5,760 B. No GPU texture, so retained GPU bytes are 0. Temporary bake
  workspace: 7,992 B for the local scene/AABB array. No per-frame regeneration.
- Each probe ray tests room boundaries and up to 256 object AABBs. Actual
  cargo-room AABBs: 26; actual box tests: 1,900,957 in the recorded run.
- Rendering: trilinear RGB sampling plus AO interpolation in the existing
  per-vertex `light_shade` path. No custom shader was added; shader cost is 0,
  and the measured CPU sampling cost is included in frame timing.

The field is indirect-only. Primary probe rays accumulate surface albedo times
direct light at the hit, then continue with bounded cosine bounces. In combined
mode the probe contribution replaces 75% of the flat industrial ambient before
adding the RGB field; direct light is not added a second time at the original
surface. AO reduces the field contribution in occluded regions.

## Recorded measurements

Recorded on the Linux host at 1280x720; timings are noisy and not acceptance
thresholds.

- Probe generation: 40.4–158.7 ms across Linux/Windows observed runs; latest
  packaged Windows bake 40.371 ms, final Linux bake 73.950 ms. The 20–100 ms
  hypothesis was in the right range but variable.
- Stationary n=180: direct 25.394 ms / 39.4 FPS; full 28.138 ms / 35.5 FPS.
- Traversal n=180: direct 28.304 ms / 35.3 FPS; full 28.297 ms / 35.3 FPS.
- Packaged Windows no-argument launcher: latest total startup 716.013 ms;
  observed 716–3887 ms across runs. The startup varies with disk/window state.
  Exact launcher:
  `...\experiments\glon-gcs13-lighting-probes\dist\windows\bay\run-gcs13-bay.bat`.
- Probe hash `76a6738244298675`, identical across repeated runs with the same
  scene/lattice/mode. Image SHA-256
  `5371f92846c1f87c4f7aeaa64f8d69c9f4a0511d78fb67225457a5cbdfedc1c3`
  is identical for repeated full-mode runs.
- Combined-vs-direct image mean differences (1280x720 RGB): camera 15
  [2.83, 1.93, 4.09] levels; camera 23 [2.11, 1.52, 3.95]; camera 32
  [2.75, 1.42, 4.24]. Probe-only is much darker: means approximately
  [39.4,32.5,20.4] vs [72.6,65.4,52.5] on camera 15.
- Clean compartments `16-crew-objects`, `18-screen-close`,
  `19-machinery-close` are pixel-identical between direct and full modes.

## Visual assessment

- Indirect field is present, smooth and spatially varied; probe-only shows
  coloured warm fill and darker machinery/occluded areas.
- Combined mode adds modest fill to walls, floor, ceiling and equipment. The
  observed difference is too small to claim a material visual improvement over
  accepted GCS-12 at the reviewed cameras.
- Low-resolution probes and scalar RGB interpolation leak around large objects;
  some wall/ceiling fill is broader than the actual local occlusion. The AO
  byte reduces but does not eliminate this.
- Dark probes inside machinery are invalidated rather than relocated; 112 of
  1,152 probes are skipped. Coverage remains smooth after valid-weight
  interpolation.
- Generated lighting is additive/ambient-like; it does not add directional
  specularity, shadows or PBR response.
- Probe-only mode is intentionally dark and is a diagnostic, not an accepted
  replacement.

## Dynamic limitations

The bake is static. Moving objects, opening doors, switching lights and
destroying equipment do not update the field. A dynamic update would require
rebaking affected probes or time-sliced updates; none is implemented. Doors and
corridors are treated as closed room boundaries for this experiment.

## Verification

- GCS-13 architecture hash `db86ac0ebd0b1309`, object hash
  `d6d1df77a3a10013`, identical to GCS-12; collision/navigation PASS.
- 84 objects, 19 object types, 1,797 boxes, 22,016 triangles.
- Material scene/material test PASS; 11 QUOD images and licensing unchanged.
- 100-room generator ALL PASS; GCS-7 library test PASS.
- Frozen S1 integrity PASS.
- 1,040 valid probes, 16,640 actual rays, deterministic hash, retained CPU
  10,352 B, retained GPU 0, temporary workspace 7,992 B.

## Comparison evidence

- `evidence/comparison/GCS13-direct-probe-combined.png`: identical-camera
  direct / probe-only / combined views for cameras 15, 23 and 32.
- `evidence/comparison/state-off`, `state-ao-only`, `state-ao-full`: full-size
  selected frames.
- `evidence/comparison/clean-preservation`: clean-room comparisons.
- `evidence/tests`: architecture, object, scene, material, grid, GCS-7 and
  frozen-S1 logs.
- `evidence/bench`: stationary and traversal logs.

## Recommendation

Retain GCS-12 as the accepted lighting system. The probe feature is safe,
bounded and reusable, but the current scalar field does not provide a
worthwhile visual improvement at this quality level. If pursued later, test
directional irradiance (for example compact SH), stronger occlusion-aware
weighting, and object-aware probe relocation; do not refine indefinitely
without a visual acceptance target. No push, merge, tag or deployment.
