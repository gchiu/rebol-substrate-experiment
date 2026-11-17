# G6k — north corridor completion

Status: **THIRD WALL CORRECTION IMPLEMENTED AND AUTOMATED-VERIFIED; NATIVE
WINDOWS VISUAL ACCEPTANCE PENDING.** Experimental branch only; no release.

- Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6k-corridor`
- Branch: `glon-avp-g6k-corridor`
- Baseline: accepted G6j.3 closure `18d204a49f11014a4476b3f72e1e112e55a49209`
- Initial implementation: `209d6ff922447a8090de83664c7a7d374dfbb36e`
- Overlay wall correction: `2d4967ae5395213c627ea7b50c43b25ed3ff0ec6`
- Base-surface correction: `637aa1ff3af984425d46371c693418a3fcbb59ac`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`
- Windows executable: `dist/g6k/windows/doom.exe`, 8,220,672 bytes
- SHA-256: `45042466c9f47cf409683dbf91c96c5a96f34332c99031cd5888c3a45afc9fa3`
- Launcher: `dist/g6k/windows/run-g6k.bat`

G6j.3 and the published G6j.2 release are untouched. No merge, push, tag,
publication or deployment.

## 1. Corridor identified

The unfinished area is the existing long north corridor:

```text
x = 768..1152
y = 384..1024
z = 0..128
```

It had Glon-owned geometry and collision plus the shared floor/ceiling, but no
wall skins, trim, ceiling structure or lighting. Before captures show black
wall/ceiling voids.

## 2. Established root cause of the repeated Windows rejection

The intended wall art was not the surface the user was seeing.

The north corridor shares the existing `gl_wall()` base-wall renderer. That
renderer selected:

- `GT_SERVICE` (`service_v2.png`) for material 1/3 walls;
- `GT_PANEL` (`panel_v2.png`) for material 2 walls.

Both are blue-grey service textures with small white fastener squares and
yellow-orange rectangles. The native Windows screenshot matches those source
images exactly. The walls were therefore rendering correctly — but as the
shared **base service walls**, not as the intended industrial decoration.

The first two G6k passes added decorative quads **in front of** those base
walls:

- pass 1 used additive `eng_wall_bay_x()` boxes: flat grey slabs plus black
  lower wedges;
- pass 2 removed the additive boxes and placed direct panel quads at only
  0.12–0.30 world units off the wall.

That overlay was not reliably the visible surface on native Windows; the base
`gl_wall` surface remained what the user saw. In addition, the steel crop used
for the overlay, `GT_ART_WALL` at `u=0.02..0.14`, is only a narrow seam/bolt
strip, not the detailed recessed-panel artwork. Even where the overlay did show,
it read as a plain grey wall.

This is **incorrect texture selection plus incorrect surface placement/overlap**,
not a missing texture, crop-only problem or a missing OpenGL binding. The
textures were present and binding; the wrong layer was visible. The design was
also wrong in reusing a plain steel strip as the full wall field.

Evidence:

- `evidence/g6k/textures/sampled-regions.png` compares the full
  `GT_ART_PANEL`, the full `GT_ART_WALL` A-3 bulkhead, the old narrow crop, and
  the `GT_SERVICE` texture seen on the rejected walls.
- Disabling the base wall pass in a diagnostic capture changed the surface; the
  base service texture was the rejected wall.
- The accepted east corridor’s base/art layering was compared directly: its
  successful walls paint the base boundary surfaces, not only an overlay.

## 3. Correction

Commit `637aa1f` paints the north corridor’s base boundary surfaces themselves:

- `gl_north_wall()` classifies the north corridor east/west base walls
  (`x=1152`, `x=768`, `y>=384`).
- `gl_wall()` selects **`GT_ART_PANEL`** for those walls and maps the full panel
  texture with `u=length/80`, one recessed panel per 80-unit bay.
- The previously missing west span `x=768, y=640..1024` is added as a
  visual-only `gl_wall` span so it uses the same panel treatment.
- The junction end face is painted from the north side with the panel art; the
  east corridor’s existing south-wall base is left unchanged.
- The redundant overlay base skin and panel quads were removed. Thin flat ribs,
  ceiling panels/beams/fixtures, conduits, guide strips and deck seams remain.

No new bitmap, texture, material, shader or renderer abstraction was added. No
`doom.glon` change. No geometry, collision, door, enemy, cocoon, weapon,
navigation, memory or gameplay change. Floor and ceiling were not modified.

## 4. What the screenshots actually show

I inspected the rendered captures directly (not just pixel statistics):

- `after/05-north-lookback.png`: both side walls are now dark, weathered
  industrial steel with recessed vented panels. The blue-grey/white/yellow
  service motif is gone. The bay rhythm is regular, like the accepted east
  corridor, but the surface is detailed rather than flat.
- `after/02-north-entry.png`, `03-north-mid.png`: both sides show the same panel
  treatment, with the A-3 bulkhead at the far end.
- `after/08-north-west-wall.png`, `09-north-east-wall.png`: close wall views show
  the recessed vent, panel framing, bolts and rust variation.
- `after/01-east-corridor.png`: **pixel-identical** to the last accepted east
  corridor state (difference bbox `None`).
- No obvious black gaps or z-fighting are visible in the reviewed north views.
  The remaining visual limitation is repeated bay composition, consistent with
  the existing east corridor.

## 5. Verification

Actual results after the base-surface correction:

- `--self-test`: **PASSED**
- `--cocoon-test`: **PASSED**
- `--collision-probe-test`: **PASSED**
- `--entrance-test`: **PASSED**
- `--g6i2-gameplay-test`: **PASSED**
- `./check-frozen-s1.sh`: **PASSED** (`f90496c…`)
- `python3 tools/gen_cocoon_sprites.py --check`: **OK**
- `--gl-g6k-shots`: completed; all 11 poses rendered
- East corridor vs last accepted state: **pixel difference bbox `None`**

The full `make test` was not completed within the 10-minute tool timeout in an
unrelated long IDM traffic test; no failure was emitted. The focused results
above are authoritative for this change.

## 6. Evidence

- `evidence/g6k/compare-before-after.png`
- `evidence/g6k/compare-east-vs-north-wall.png`
- `evidence/g6k/compare-east-vs-north-junction.png`
- `evidence/g6k/textures/sampled-regions.png`
- `evidence/g6k/textures/wall_recess_panel-full.png`
- `evidence/g6k/textures/wall_bulkhead_steel-full.png`
- `evidence/g6k/textures/service-v2-observed-before.png`
- `evidence/g6k/after/01..11`
- Copies under `dist/g6k/evidence/g6k/`

## 7. Intent-to-outcome gap

1. Human intent: “Finish the existing unpainted corridor,” consistent with the
   completed industrial room/east corridor.
2. The corridor’s collision and shared floor/ceiling existed; wall decoration
   did not.
3. First pass: additive wall-bay boxes produced flat slabs and black wedges.
4. Second pass: removed the artifacts but left the base `gl_wall` service
   surface visible, and used a plain steel crop for the overlay. The user saw
   the base service walls.
5. Evidence: the rejected wall matches `service_v2.png`, not the corridor art;
   the base wall mapping and diagnostic captures confirm the visible layer.
6. Final correction: paint the base boundary surfaces with existing panel art
   and remove the redundant overlay. This required better composition and
   correct layer replacement, not a new texture or rendering system.
7. Visual self-evaluation changed the outcome: inspecting the normal and close
   views showed the repeated service/white/yellow motif still present after the
   overlay correction; the render was not accepted merely because calls existed.

## 8. Windows build

- `D:\repos\glon-worktrees\glon-avp-g6k-corridor\dist\g6k\windows\run-g6k.bat`
- Executable SHA-256:
  `45042466c9f47cf409683dbf91c96c5a96f34332c99031cd5888c3a45afc9fa3`
- Separate from G6j.3 and the published G6j.2 build.

No native Windows visual acceptance is claimed. The screenshots are Linux
OpenGL/D3D12 renderer captures; the packaged executable must be inspected on
Windows.

## 9. Remaining limitations

- Native Windows visual acceptance is pending; this is the third wall pass and
  still subject to human judgement.
- The walls now use the recessed panel art with a regular 80-unit bay rhythm;
  this is consistent with the existing east corridor but remains repetitive.
- The junction end face is treated from the north side only; the east corridor’s
  south-wall base remains unchanged and its view is pixel-identical.
- No new material or geometry-authoring system was added.
