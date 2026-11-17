# G6k — north corridor completion

Status: **IMPLEMENTED AND AUTOMATED-VERIFIED; NATIVE WINDOWS VISUAL ACCEPTANCE
PENDING.** Experimental branch only; no release.

- Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6k-corridor`
- Branch: `glon-avp-g6k-corridor`
- Baseline: accepted G6j.3 closure `18d204a49f11014a4476b3f72e1e112e55a49209`
- Initial implementation: `209d6ff922447a8090de83664c7a7d374dfbb36e`
- Wall correction: `2d4967ae5395213c627ea7b50c43b25ed3ff0ec6`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`
- Windows executable: `dist/g6k/windows/doom.exe`, 8,216,064 bytes
- SHA-256: `f22a31dd19ff1270e56f854ab3dd5e4e82667d6ef5fb929539660808ae503a84`
- Launcher: `dist/g6k/windows/run-g6k.bat`

G6j.3 and the published G6j.2 release are untouched. No merge, push, tag,
publication or deployment.

## 1. Corridor identified

The unfinished area is the existing **long north corridor**:

```text
x = 768..1152
y = 384..1024
z = 0..128
```

It is the right-angle continuation beyond the painted east A-3 corridor. It had
Glon-owned geometry and collision plus the shared floor/ceiling planes, but no
wall skins, trim, ceiling structure or lighting. Before captures show black
wall/ceiling voids.

The room and east corridor already have authored treatments. No other candidate
was designated unfinished.

## 2. Existing resources reused

- `GT_ART_PANEL` / `assets/corridor/wall_recess_panel.png`
- `GT_ART_WALL` / `assets/corridor/wall_bulkhead_steel.png`
- `GT_ART_FLOOR` / `assets/corridor/floor_plate.png`
- `GT_CEIL_PANEL` / `sprites/textures/ceiling_panel.png`
- Existing helpers: `eng_fixture`, `gl_tex_quad_tint`, `gl_tex_plane`,
  `gl_box`, `gl_cyl_y_tex_smooth`, `gl_glow_wall_x`, `gl_glow_quad`.

No new bitmap, texture, material, shader, renderer abstraction or Glon
vocabulary was added.

## 3. Initial implementation and wall failure

`209d6ff` added `gl_north_corridor()` and completed the missing sector with
full wall skins, bays, ceiling panels/lights, guide strips and a far bulkhead.
The floor and ceiling were accepted. Native Windows human inspection rejected
the walls: repetitive flat grey panels and black jagged artifacts along the
lower-left wall.

Root cause of the wall failure:

- The first wall pass reused `eng_wall_bay_x()`, which creates an **8-unit-deep
  box** and an **additive** `GT_ART_PANEL` quad in front of the wall. The
  additive quads became flat grey slabs.
- The base wall was a full `GT_ART_PANEL` tiling; its dark gaps plus the box
  frames/side faces produced black wedges at the lower wall.
- Deep flat base blocks added more dark faces near the floor.
- This differed from the completed east corridor, which places dark,
  non-additive panel artwork directly on a painted wall surface.

## 4. Wall correction

`2d4967a` corrects only the walls:

- Base wall: clean `GT_ART_WALL` crop (`u 0.02..0.14`, `v 0.02..0.98`) tiled in
  80-unit segments; no A-3 sign in the field.
- Recessed panels: direct `GT_ART_PANEL` quads on the wall plane, one image per
  bay, non-additive, matching the east corridor.
- Ribs: thin flat painted strips instead of deep grey boxes.
- Removed the deep lower wall blocks that caused black wedges.
- Kept the existing floor, ceiling, lights, guide strips, geometry, collision
  and gameplay.

No `doom.glon` change. No geometry, collision, door, enemy, cocoon, weapon,
combat, navigation, tracking, memory or loader change. No new assets.

## 5. Intent-to-implementation record

1. **Human intent:** "Finish the existing unpainted corridor."
2. **Discovered:** the north corridor was the only rendered, unpainted
   extension; the room/east corridor were authored.
3. **Reused:** existing corridor steel/panel/floor art, ceiling panels, wall
   bay/fixture/lighting primitives and structural primitives.
4. **Independent decisions:** full wall skins; recessed bays; ceiling
   panels/beams/four fixtures; warm guide strips; deck seams; conduit runs; one
   far A-3 bulkhead marker.
5. **New code/assets:** one visual composition function, one diagnostic command,
   and the wall correction. No new assets.
6. **Composition or new implementation:** primarily composition of existing
   materials/helpers, plus one renderer-side composition function. No new
   material system.
7. **Missing capability:** no generic corridor-authoring/per-sector material
   assignment path; the host hardcodes the room/east corridor. A sector-specific
   function was sufficient; no architectural extension was implemented.

## 6. Verification

Actual focused results after the wall correction:

- `--self-test`: **PASSED**
- `--cocoon-test`: **PASSED**
- `--collision-probe-test`: **PASSED**
- `--entrance-test`: **PASSED**
- `--g6i2-gameplay-test`: **PASSED**
- `./check-frozen-s1.sh`: **PASSED** (`f90496c…`)
- `python3 tools/gen_cocoon_sprites.py --check`: **OK**
- `--gl-g6k-shots`: completed; wall views included

The east-corridor comparison differs only by a 4x6-pixel sliver at the north
turn opening where the newly treated corridor becomes visible; the east
corridor's own field is unchanged. This is not a geometry or gameplay change.

The full `make test` was attempted but did not complete within the 10-minute
tool timeout while running an unrelated long IDM traffic test; no failure was
emitted. The focused results above are authoritative for this change.

## 7. Before/after evidence

- `experiments/glon-doom/evidence/g6k/compare-before-after.png`
- `experiments/glon-doom/evidence/g6k/compare-east-vs-north-wall.png`
- `experiments/glon-doom/evidence/g6k/before/`
- `experiments/glon-doom/evidence/g6k/after/`
- `after/07-east-north-wall.png` — completed east wall reference
- `after/08-north-west-wall.png`, `09-north-east-wall.png`,
  `10-north-west-close.png`, `11-north-west-low.png` — repaired north walls
- Copies under `dist/g6k/evidence/g6k/`

Equivalent fixed camera positions are used where a before image exists.

## 8. Windows build

- Launcher: `D:\repos\glon-worktrees\glon-avp-g6k-corridor\dist\g6k\windows\run-g6k.bat`
- Executable SHA-256: `f22a31dd19ff1270e56f854ab3dd5e4e82667d6ef5fb929539660808ae503a84`
- Separate from G6j.3 and the published G6j.2 build.

No native Windows visual acceptance is claimed. The screenshots are Linux
OpenGL renderer captures; the user must inspect the packaged Windows build.

## 9. Remaining limitations

- Native Windows visual acceptance is pending; the previous Windows rejection
  is why the wall correction exists.
- The walls now use direct panel artwork and clean steel segments, but the bay
  rhythm remains regular like the existing east corridor.
- One existing A-3 bulkhead sign marks the far end.
- No new material or geometry-authoring system was added.
