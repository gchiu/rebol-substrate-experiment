# G6k — north corridor completion

Status: **IMPLEMENTED AND AUTOMATED-VERIFIED; NATIVE WINDOWS VISUAL ACCEPTANCE
PENDING.** Experimental branch only; no release.

- Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6k-corridor`
- Branch: `glon-avp-g6k-corridor`
- Baseline: accepted G6j.3 closure `18d204a49f11014a4476b3f72e1e112e55a49209`
- Implementation commit: `209d6ff922447a8090de83664c7a7d374dfbb36e`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`
- Windows executable: `dist/g6k/windows/doom.exe`, 8,216,064 bytes
- SHA-256: `b47a4fa8bfcba3821b88c0aeb2eb0a9cbe8ea5f83943acd23c7d6ac2a26b1860`
- Launcher: `dist/g6k/windows/run-g6k.bat`

G6j.3 and the published G6j.2 release are untouched. No merge, push, tag,
publication or deployment.

## 1. Corridor identified

The unfinished area is the **long north corridor**:

```text
x = 768..1152
y = 384..1024
z = 0..128
```

It is the existing right-angle continuation beyond the painted east A-3
corridor. The room and east corridor are rendered by `gl_engineering_room()` and
`gl_corridor_static()`, but the north corridor had only shared world floor /
ceiling planes and no wall skins, trim or light fixtures. From inside it, the
side walls and large parts of the ceiling read as a black void.

This is not a new corridor. The geometry, floor plan and collision are the
existing level geometry.

## 2. Existing resources discovered and reused

- Corridor art: `GT_ART_PANEL` (`assets/corridor/wall_recess_panel.png`),
  `GT_ART_WALL` (`wall_bulkhead_steel.png`), `GT_ART_FLOOR`
  (`floor_plate.png`).
- Ceiling material: `GT_CEIL_PANEL` (`sprites/textures/ceiling_panel.png`).
- Existing composition helpers: `eng_wall_bay_x()`, `eng_fixture()`,
  `gl_tex_quad_tint()`, `gl_tex_plane()`, `gl_box()`,
  `gl_cyl_y_tex_smooth()`, `gl_glow_wall_x()`, `gl_glow_quad()`.
- Existing east-corridor visual language: recessed steel wall bays, dark
  ceiling, warm lower guide strips, structural ribs and work lights.

No new bitmap, texture, material, shader or renderer abstraction was added.

## 3. Changes made

`experiments/glon-doom/doom-host.c`:

- Added `gl_north_corridor(float light)`, a visual-only north-corridor
  treatment using the resources above.
- Added `--gl-g6k-shots`, a fixed-camera before/after capture command for the
  east corridor and four north-corridor views.
- Called `gl_north_corridor(light)` from `gl_corridor()` after the existing
  corridor pass.

`experiments/glon-doom/evidence/g6k/`:

- `before/` and `after/` 960x600 captures;
- `compare-before-after.png`.

No `doom.glon` change. No geometry, collision, door, enemy, cocoon, weapon,
combat, navigation, tracking, memory or loader change. No new assets.

## 4. Intent-to-implementation record

1. **Human intent:** "Finish the existing unpainted corridor."
2. **Discovered:** the north corridor is the only rendered-but-unpainted
   extension; the room/east corridor already have authored treatments.
3. **Reused:** existing corridor steel/panel/floor art, ceiling panels, room
   wall-bay and fixture helpers, lighting/glow primitives and structural
   geometry primitives.
4. **Independent decisions:** full side skins to close the black gaps; repeating
   recessed bays and steel ribs; ceiling panels/beams/four existing light
   fixtures; warm lower guide strips; deck seams; conduit runs; one far A-3
   bulkhead sign using the existing bulkhead texture.
5. **New code/assets:** one visual composition function and one diagnostic
   command. No new assets.
6. **Composition or new implementation:** primarily composition of existing
   materials and helpers; one new renderer-side composition function. No new
   material system or vocabulary.
7. **Missing capability:** there is no generic corridor-authoring / material
   assignment path for non-room sectors; the host hardcodes the east corridor
   and engineering room. A small sector-specific composition function was
   sufficient, so no architectural extension was proposed or implemented.

## 5. Verification

Actual commands:

- `--self-test`: **PASSED**
- `--cocoon-test`: **PASSED**
- `--collision-probe-test`: **PASSED**
- `--entrance-test`: **PASSED**
- `--g6i2-gameplay-test`: **PASSED**
- `./check-frozen-s1.sh`: **PASSED** (`f90496c…`)
- `python3 tools/gen_cocoon_sprites.py --check`: **OK**
- `--gl-g6k-shots`: completed and produced before/after captures
- East-corridor before/after pixel difference: **none** (`bbox=None`, sum 0)

The full `make test` was attempted but did not complete within the 10-minute
tool timeout while running an unrelated long IDM traffic test; no failure was
emitted. Focused tests above are the actual results for this change.

## 6. Before/after evidence

- `experiments/glon-doom/evidence/g6k/compare-before-after.png`
- `experiments/glon-doom/evidence/g6k/before/02-north-entry.png`
- `experiments/glon-doom/evidence/g6k/after/02-north-entry.png`
- `experiments/glon-doom/evidence/g6k/before/03-north-mid.png`
- `experiments/glon-doom/evidence/g6k/after/03-north-mid.png`
- `experiments/glon-doom/evidence/g6k/before/04-north-deep.png`
- `experiments/glon-doom/evidence/g6k/after/04-north-deep.png`
- `experiments/glon-doom/evidence/g6k/before/05-north-lookback.png`
- `experiments/glon-doom/evidence/g6k/after/05-north-lookback.png`

The views use identical cameras. The east corridor is pixel-identical.

## 7. Windows build

- Launcher: `D:\repos\glon-worktrees\glon-avp-g6k-corridor\dist\g6k\windows\run-g6k.bat`
- Executable SHA-256: `b47a4fa8bfcba3821b88c0aeb2eb0a9cbe8ea5f83943acd23c7d6ac2a26b1860`
- Separate from G6j.3 and the published G6j.2 build.

No native Windows visual acceptance is claimed. The supplied before/after
captures are renderer captures from the Linux OpenGL path; the user must inspect
the packaged Windows build.

## 8. Remaining limitations

- Native Windows visual acceptance is pending.
- The north corridor now has a consistent industrial treatment but is still a
  bounded visual composition; it is not a unique bespoke environment.
- The far bulkhead uses one existing A-3 sign as a destination marker.
- Side-bay and rib spacing is deliberately regular, matching the existing
  corridor language rather than introducing a new art direction.
- No new material system, geometry authoring capability or gameplay feature was
  added.
