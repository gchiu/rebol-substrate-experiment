# GCS-11 Phase B rendering investigation and correction

Date: 2026-11-19. Branch: `glon-gcs11-materials`. Base: `25b38e2`.
Scope: correct the Phase B object rendering; do not start Phase C.

## Symptoms reported from manual Windows playtest

- Objects appeared largely untextured and flat.
- Objects looked excessively primitive.
- Visible geometric/rendering glitches.

## Method

Diagnostics were added before fixes:

```sh
./build/glon-gcs11 --render-diagnostic specs/spaceship.glon evidence/phase-b-correction
./build/glon-gcs11 --object-test specs/spaceship.glon
./build/glon-gcs11 --arch-shot specs/spaceship.glon evidence/phase-b-correction
./build/glon-gcs11 --model-bench 60
```

`--render-diagnostic` prints GL vendor/renderer/version, depth query, raylib and
applied near/far planes, every active surface texture ID/size/repeat, finish
surface assignments, and the coplanar-part audit. `--object-test` runs the dry
geometry audit for all ten procedural definitions. The evidence is preserved in
`evidence/phase-b-correction/render-diagnostic.txt` and
`evidence/phase-b-correction/object-audit.txt`.

## Findings and fixes

### 1. Texture binding was correct; the object UV scale was not

All object body/trim/accent surfaces were bound to OpenKTG textures (texture IDs
3, 4, 6, 8, 9, 10; 256×256). Surface slot 4 (bed) is unbound because the GCS-11
material scene intentionally defines no bed material; no object uses that slot.
The imported Kenney texture is also loaded (512×512, 1,048,580 B uploaded).

The flat appearance was not a failed bind. Object parts used the surface repeat
(2.2–3.0 m per tile), so small boxes sampled a fraction of an already
low-contrast panel texture. Object parts now use an explicit 0.45 m repeat
(`GCS11_OBJECT_UV_REPEAT`), which makes the panel grain and the door/vent
ribbing visible. World surfaces keep their approved 2.0–3.0 m repeats.

A correction-path bug was caught and fixed: the first tint implementation
multiplied world surfaces by their dark base colours, turning floors nearly
black. Tints now apply only when an explicit object UV override is supplied;
world surface calls still use white tint and are pixel-compatible with the
approved Phase A views.

### 2. Normals and lighting were present but too flat

Every box face emits a world normal and per-vertex lighting; top and side faces
already differ. Small objects still looked flat because the ambient term
dominated and the body materials were pale and smooth. Object finishes now
apply a restrained per-role tint (body/trim/accent) and the bridge accent uses
the darker textured door material for contrast. Lighting, not texture baking,
remains the illumination source.

### 3. Coplanar geometry caused z-fighting

A dry-run AABB face audit found 23 coplanar face pairs. Real fixes:

- screen UI bars were coplanar with the screen face; moved forward with a gap;
- screen bottom mount shared the bezel bottom plane; raised;
- desk modesty panel met the underside of the top exactly; shortened;
- bed footboard met the mattress end exactly; moved outward;
- locker/cabinet body bottoms met plinth tops; body now overlaps the plinth;
- locker/cabinet top caps met the body top plane; made proud;
- locker/cabinet doors met plinth/top trim planes; adjusted;
- cabinet instrument strip met the door front plane; moved forward;
- crate top/bottom rails met the body planes; moved inward;
- machinery top housing met the body back plane; moved forward;
- machinery vent slats met the body front plane; moved forward;
- console cable conduit met the base back plane; moved back;
- chair casters touched the arm planes; lowered.

After the fixes the audit reports 0 coplanar pairs for types 0–8. Type 9
reports 5 hits between the cylindrical tank and its spherical cap; this is an
AABB approximation false positive (the sphere is curved and both parts share the
same role/surface), not coincident flat geometry.

### 4. Depth, near/far and clipping

Raylib's default cull distances are near 0.01 m and far 1000 m. The host now
sets an explicit projection of near 0.05 m and far 300 m for the 3D scene
(`begin_precise_mode3d`). The world is roughly 100 m across and player radius
is 0.35 m, so there is no normal near-plane clipping and the far plane still
contains the scene.

`glGetIntegerv(GL_DEPTH_BITS)` returned 0 on both WSLg/D3D12 and native
Windows/AMD; the core-profile default framebuffer does not report the bit depth
in this environment. GLFW's default depth buffer is 24-bit, which is adequate
for this scene. The query result is preserved in the diagnostic; it is not used
as a claim of a specific bit depth.

### 5. Stationary vs moving camera

`--render-diagnostic` writes `diag-stationary.png` and `diag-moved.png` from two
camera positions. The same coplanar artifacts were present in both before the
fix, which identifies them as geometry/depth issues rather than camera motion.
After the fixes, both views are clean; the 600-frame stationary and traversal
benchmarks also complete without artifacts.

### 6. Objects were too primitive

The procedural console, desk and chair received additional real geometry:
console screen hood, side supports, lower vent slats and cable conduit; desk
return shelf with supports and a cable grommet; four-arm chair base with
casters. Existing object detail (locker/cabinet doors, vents and handles, bed
legs/blanket/pillow, medical rails/IV pole, cargo framing, machinery pipes and
tank) is retained. No new material graph was created.

## Imported model experiment

A CC0 Kenney Space Station `computer-system.glb` was added as a reusable
resource (`assets/kenney-space-station/`) and is selected by Glon object type
10. It is normalized to 1.30 m width, sits on the floor, uses the same placement
record, collision definition, rotation and scale as the procedural console, and
receives a per-finish `DrawModelEx` tint. The host loads it once; every instance
reuses the same raylib `Model` and 512×512 kit texture.

### Comparison

| Property | Procedural console | Imported Kenney console |
|---|---|---|
| Definition | 22 procedural parts | 1 GLB mesh, 1 material |
| Triangles | 264 (22 boxes) | 176 |
| Textures | reuses existing 8 OpenKTG graphs | 1 shared 512×512 kit colormap |
| Extra texture bytes | 0 | 1,048,580 B uploaded (7,440 B PNG) |
| Load cost | code only | 1.7–2.2 ms Windows, 23–27 ms WSLg |
| Material control | body/trim/accent surfaces + tints | per-instance tint where supported |
| Runtime lighting | per-vertex light model | raylib default material shader (unlit) |
| Visual result | consistent clean spacecraft style, more boxy | more organic shape, saturated palette; lighting mismatch |
| Composition | same `arch/objs` record | same `arch/objs` record, type 10 |

`--model-bench 60` draws 100 instances per frame:

| Platform | Imported avg | Procedural avg | Imported per instance | Procedural per instance |
|---|---:|---:|---:|---:|
| Windows | 1.025 ms | 6.292 ms | 10.25 µs | 62.92 µs |
| Linux/WSLg | 8.527 ms | 13.955 ms | 85.27 µs | 139.55 µs |

The imported model is substantially cheaper per instance because it is one
`DrawModelEx` call; procedural consoles submit 22 parts. The trade-off is that
the imported model does not participate in the room vertex-lighting model and
its palette is stylistically different. It is a viable reusable resource, but
a production integration would need a lighting/shader bridge and an art-direction
pass.

## Final Phase B correction measurements

Windows interop, 1280×720, 600 frames:

| Scene | Avg ms | p95 ms | FPS | Boxes | Triangles | Object parts |
|---|---:|---:|---:|---:|---:|---:|
| No objects (surface baseline) | 2.136 | 2.681 | 468.1 | 1002 | 12024 | 0 |
| Corrected objects, stationary | 4.739 | 5.523 | 211.0 | 1450 | 17576 | 496 |
| Corrected objects, traversal | 4.749 | 5.635 | 210.6 | 1450 | 17576 | 496 |

Linux/WSLg (ranges over repeated runs): corrected objects 14.190–17.993 ms /
55.6–70.5 FPS stationary, 14.656–17.512 ms / 57.1–68.2 FPS traversal; baseline
10.632–13.529 ms / 73.9–94.1 FPS. Startup 288–310 ms on
Windows; OpenKTG textures 2,097,152 B; imported texture 1,048,580 B; total
texture memory 3,145,732 B; host object records 1,720 B; loader 45,811; heap
34,768; GC 2.

## Industrial cargo bay preservation (2026-11-19)

The industrial milestone extends the same rendering path rather than replacing
it. Concrete preservation checks:

- Object UV repeat remains 0.45 m and per-role tints remain restricted to
  object parts; world surface repeats and white tint are unchanged.
- Projection remains near 0.05 / far 300; `GL_DEPTH_BITS` still reports 0 on
  WSLg and native AMD while GLFW's default depth buffer is 24-bit.
- The dry coplanar audit now checks flat box faces only and explicitly ignores
  curved-primitive AABB contacts (`box_faces_only=1`). All **18 procedural
  definitions** report 0 coplanar box-face pairs; the previous type-9
  cylinder/sphere AABB false positives are no longer reported as face pairs.
- Eight new industrial object definitions are added; none reuses a texture
  graph differently in clean rooms. Palette 3 remaps the existing eight graphs
  for the cargo bay only.
- Clean-room Linux screenshots are pixel-identical to the approved Phase B
  correction for every clean view except `03-laboratory.png`, whose doorway now
  reveals the industrial cargo bay. No clean surface/material/object changed.
- Industrial all-object Windows 600-frame run: 6.736 ms / 148.5 FPS stationary,
  6.524 ms / 153.3 FPS traversal, 1,796 box submissions, 21,728 triangles and
  885 object parts. Linux/WSLg: 13.608 / 13.597 ms, 73.5 FPS.
- Evidence: `evidence/industrial-cargo-bay/` and
  `evidence/windows-industrial-cargo-bay/`; full milestone report in
  `INDUSTRIAL-CARGO-BAY.md`.

## Limits

- The imported model is a comparison resource only; no external model library
  was built.
- The imported model uses raylib's default unlit material shader; per-room
  lighting integration is not implemented.
- Procedural objects remain low-poly; the correction improves detail and
  removes glitches, not photoreal fidelity.
- No Phase C, enemies, combat, Android, material refinement, editor, push,
  merge, tag or deployment.

## Materials/lighting extension preservation (current)

The industrial materials/lighting extension loads 11 display graphs and adds a
palette-3 industrial light profile. To preserve the accepted clean rendering
state, the world renders clean rooms/objects first, then the industrial palette
surfaces/objects. This is a generic palette-3 ordering rule.

Clean preservation checks compare the combined shots against the accepted
industrial-cargo-bay evidence: 15/21 clean views are pixel-identical (one view
has a single 16-level pixel), and the changed regions in the laboratory,
engineering, access-panel, crew and bed views are the cargo bay seen through
doorways/openings. The clean machine close-up is identical. See
`evidence/industrial-lighting/clean-preservation.txt`.

No PBR/deferred renderer, shadow map, normal-map binding or full lighting-probe
system was introduced. The industrial lighting remains CPU per-vertex with
ray/AABB occluders and a bounded 12×12 floor grid.
