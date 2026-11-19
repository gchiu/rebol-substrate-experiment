# Bounded cargo-bay lighting-probe proposal

**Status:** proposal only; **not implemented**. Requires explicit approval.
**Reference:** `daivuk-64kb-shooter-techniques` in OpenViking; owner-supplied
external summary, not independently verified source-code findings.

## Why this is separate

The daivuk reference describes startup-generated lighting probes (about 250,000
probes, 16 bounce rays, shader lookup) instead of stored lightmaps. Glon
currently uses deterministic per-vertex ambient/point/bounce approximation plus
unshaded emissive geometry. A probe volume is therefore a rendering-system
change, not a texture correction.

## Proposed bounded experiment

Scope to the existing cargo bay (10 x 10 x 4.2 m), static geometry, no new
architecture or object catalogue.

- Probe lattice: **16 x 12 x 6 = 1,152 probes**, about 0.625 m x 0.833 m x
  0.70 m spacing. This is deliberately far below daivuk's 250,000 probes.
- Per probe: RGB irradiance/visibility; four deterministic bounce rays in the
  first experiment, with optional six directions if quality justifies it.
- Ray set: 1,152 x 4 x 4 = **18,432 rays** at startup, traced against the
  existing room AABBs and object collision boxes. No runtime ray tracing.
- Bake once at scene startup; invalidate only on a full scene reload. Doors,
  moving objects and dynamic lights are outside this experiment.
- Lookup: one 3D texture, trilinear sampling, applied in a small custom shader
  as a low-frequency term combined with the existing point/ambient lighting.
  Keep the existing direct-light path.
- Emissive surfaces remain **appearance only** in this experiment; optionally
  inject their positions/colours as low-weight probe sources in a later step.

## Memory estimate

| Item | Estimate |
|---|---:|
| Irradiance RGB16F, 1,152 probes | 6,912 B |
| Confidence/occlusion/validity | 2,304 B |
| 3D texture RGBA16F 16x12x6 | 9,216 B |
| Shader/program/uniform overhead | small, tens of KB driver-dependent |
| Retained probe data | **under 16 KB** excluding driver/shader overhead |
| Transient ray working set | bounded, roughly 1–2 MB if one ray record per probe/bounce is retained during bake; freed after upload |

This is a texture/lighting probe budget, not a memory-map change. It does not
raise the 65,536-cell managed map or the 2 MiB retained-texture baseline.

## Generation cost estimate

- 18,432 rays x 4 bounces against roughly 1,800 boxes is on the order of
  10^8 slab tests in the worst case if every ray tests every box.
- Mitigate with a uniform grid / room-local box lists and early AABB rejection.
- Expected target: **20–100 ms one-time startup** on the existing Linux/Windows
  host; this is an estimate until measured.
- No per-frame probe updates and no additional draw calls expected.
- Bench must separate startup bake, material preparation and steady-state frame
  time; C/B comparison alone is not sufficient.

## Shader requirements

- A small custom fragment (or vertex/fragment pair) shader that samples a 3D
  irradiance texture and adds the result to the existing lit vertex colour.
- GLSL/OpenGL 3.3-class 3D texture sampling; one extra texture unit.
- Trilinear filtering and clamped edges.
- A CPU fallback using the nearest eight probes if 3D texture support or custom
  shader setup is unavailable.
- No deferred renderer, no PBR, no screen-space effects, no additional light
  passes. If raylib does not expose the required 3D texture upload cleanly, the
  experiment must stop at the CPU fallback or request a narrowly scoped rlgl
  extension.

## Expected benefits

- More convincing low-frequency spatial illumination.
- Approximate indirect and coloured light from the cargo environment.
- Darker corners and occluded regions.
- More consistent wall/floor/ceiling/machinery response than per-vertex
  approximation alone.

## Expected limitations

- Low resolution: blocky/soft lighting, possible light leaks through thin
  geometry and around doors.
- Static bake; moving doors, objects and lights are not represented.
- No specular reflection, normal mapping or PBR response.
- No dynamic shadows or real-time occlusion.
- Emissive displays/indicators illuminate only if explicitly injected; their
  material appearance remains separate.
- Probe memory and shader cost are small, but bake complexity and visual tuning
  are the real risks.
- The daivuk reference is an owner-supplied summary; no source algorithm,
  compression format or exact ray count is being copied.

## Approval gates

1. Approve the probe resolution, ray/bounce budget and one-time cost target.
2. Approve the shader/3D-texture path and any narrowly scoped raylib/rlgl work.
3. Approve one controlled cargo-bay render comparison against the current
   vertex approximation.
4. Do not integrate into other rooms or dynamic gameplay until the bounded
   cargo experiment passes visual and performance review.
