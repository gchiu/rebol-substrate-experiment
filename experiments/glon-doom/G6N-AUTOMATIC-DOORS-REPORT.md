# G6N — automatic blast doors and shipboard signage

Status: **EXPERIMENTAL; G6N.1 follows with directional side-door activation and audio fixes.
Linux tests, evidence and Windows cross-build complete; native Windows acceptance pending.** No push, merge, tag or
release.

- Branch: `glon-avp-g6m-forward`
- Baseline: G6M forward section (`cee126a` plus uncommitted G6M work)
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows exe: `dist/g6n/windows/doom.exe`, 8,293,888 bytes
- SHA-256: `668c2525146f80b9218e4b3878fddff531b029cdb46f59ca229314af5da8d6e9`
- Launcher: `dist/g6n/windows/run-g6n.bat`

## 1. What was reused

The existing G5x yellow blast door was **not** replaced by a second system.
G6N reused:

- its two-leaf artwork (`GT_DOOR_LEFT`/`GT_DOOR_RIGHT`), sliding-panel
  appearance and door open/close audio;
- Glon-owned door state, collision and LOS authority;
- the G6M portal frames, room/corridor construction kit and `doom/seg` /
  `doom/los-seg` primitives;
- the G5Z 5×7 font and existing renderer boxes/quads/glows for signage;
- the existing G6M wall panel artwork and the `g6z`-style two-sided orientation
  idea for the new wall skins.

The genuine additions were the shared automatic controller, the per-door
configuration/state interface, per-door collision/LOS leaves, the sign
renderer and the two-sided G6M wall UV mapping.

## 2. Existing door findings

- The old x=768 blast door already had working `door-open`/`door-target`
  animation, collision, LOS occlusion, E-key activation and open/close SFX.
  It was manually activated and only 128 wide.
- Every G6L/G6M portal outside that door was permanently open: collision walls
  stopped at the portal edges and no door record existed.
- The G6M mirrored wall lettering came from one U direction being used for a
  wall viewed from both sides. The south-facing copies of the bulkhead artwork
  were mirrored. The fix is a two-sided G6M wall skin: the near face is chosen
  by depth and each face's U axis follows the viewer's screen-right direction.
- Signage uses the same four-way orientation rule directly (`g6n_sign_axis`),
  so no label needs a manual flip.

## 3. Door component

A single canonical table in `doom-host.c` (`g6n_doors[]`) is injected into Glon
at load as one flat block plus a mutable state block. The fields are:

`axis`, `position`, `start`, `end`, `proximity`, `speed`, `delay`.

The state block stores `open`, `target` and `timer` per door. State is derived,
not stored separately:

- target 0, open 0 → **CLOSED**
- target 64, open < 64 → **OPENING**
- target 64, open 64 → **OPEN**
- target 0, open > 0 → **CLOSING**

The controller opens when the player or living main Alien is within the
proximity radius, holds the timer while near, closes after the delay when
clear, and reverses immediately if an actor approaches during closing.
Collision and LOS use the two actual leaf spans:

`north/west leaf = start .. mid-travel`, `south/east leaf = mid+travel .. end`,
where `travel = width * open / 128`. The gap, collision and LOS therefore
change from the same `open` value. There is no binary invisible door wall and
no permanent door frame collision.

Door 0 keeps the accepted `door-open`/`door-target` variables as compatibility
aliases. The automatic controller is in `g6n-auto.glon`, loaded only when
automatic doors are enabled; legacy headless tests keep the old manual E-key
path.

## 4. Installed doors — 7 working instances

| # | Sign | Axis | Position | Opening | Width |
|---|---|---|---|---|---|
| 0 | ENGINEERING | x | 768 | y=256..384 | 128 |
| 1 | MAIN ACCESS | x | 1280 | y=256..384 | 128 |
| 2 | BRIDGE | x | 2144 | y=224..416 | 192 |
| 3 | COMMS | y | 224 | x=1488..1648 | 160 |
| 4 | CREW QUARTERS | y | 224 | x=1872..2032 | 160 |
| 5 | MED BAY | y | 416 | x=1488..1648 | 160 |
| 6 | ENGINEERING CONTROL | y | 416 | x=1872..2032 | 160 |

All seven use the same frame, leaves, animation, controller, collision/LOS,
state indicator and sound. The old x=768 door was brought into the same
appearance and automatic trigger; its legacy variables remain for regression
compatibility.

## 5. Signage and mirrored text

- Every door has a dark destination sign above the frame, on both faces, so it
  stays visible when the door is open or closed.
- Labels: BRIDGE, COMMS, CREW QUARTERS, MED BAY, ENGINEERING CONTROL,
  MAIN ACCESS, ENGINEERING. No unbuilt rooms were labelled.
- The sign renderer uses the existing 5×7 G5Z font and a four-direction axis
  helper. `--g6n-orientation-test` checks N/S/W/E axes.
- G6M wall skins (materials 4/5) now draw both faces with opposite U order;
  the near face is correct from either side. The bridge north and south wall
  captures show the A-3 artwork readable on both sides.
- No individual label or texture was manually reversed.

## 6. Tests and actual results

Full `make test` passed with exit 0 on the final Linux build, including:

- new `--g6n-door-test`: PASSED
- new `--g6n-orientation-test`: PASSED
- `--gl-g6n-shots`: 17 captures generated
- retained self-test, G6L/G6M station/traversal, gameplay/navigation, combat,
  cocoon, audio/SFX/E2E and frozen-S1 checks.

`--g6n-door-test` covers initial closed state, player proximity, progressive
opening, full traversal, closing delay, reopening during closing, obstruction,
closed/partial/open collision and LOS, engineering-door automation, Alien
trigger/passage, hatchling confinement, repeated cycles and independent doors.

Evidence: `experiments/glon-doom/evidence/g6n/`; packaged copy under
`dist/g6n/evidence/g6n/`.

## 7. Engineering evaluation

| Question | Result |
|---|---|
| Existing functions reused unchanged | `gl_box`, `gl_tex_quad_tint`, `gl_portal_x/y`, `gl_observation_window_x/y`, `g5z_font`, `g5z_glyph`, `doom/seg`, `doom/los-seg`, `doom/check-forward`, `doom/los-forward`, existing door art and SFX |
| Functions extended | `gl_wall` (two-sided G6M skins), `gl_corridor` (receives Status), `gl_scene`, `doom/tick` (legacy movement gated), `doom/reset` (reset-doors), status block, `get_status` |
| New Glon forms/cells | ~1,290 cells beyond G6M with auto doors off; ~532 additional cells for the optional auto controller when on. No new 512-form failure. The binding pressure was loader table/cumulative test parsing, not the 512-form block limit. |
| Loader (auto off) | after game 22,121/25,000 (2,879 free); after host blocks 23,442/25,000 (1,558 free) |
| Loader (auto on) | after host blocks 23,974/25,000 (1,026 free) |
| One shared implementation? | Yes — one controller, one leaf collision/LOS model, one renderer, one sign renderer, one sound path. |
| Hard-coded | Door leaf/frame/sign dimensions; 5×7 font; seven canonical table rows; engineering room bounds for hatchling confinement; door 0 compatibility aliases. |
| Next door configuration-only? | Yes within the compiled table/count: add one row to `g6n_doors[]` and its label, update `G6N_DOOR_COUNT`, and add a nearby screenshot pose. No new door mechanism or Glon function is needed. |

The G6N loader pressure exposed a practical limit: the automatic controller was
moved to `g6n-auto.glon` (loaded only in automatic modes), the door config was
flattened into one block, and the long `multi_scene` test helper was compacted
into two reusable scene functions. Those changes recovered enough loader space
for the complete existing test suite without changing 64K semantics.

## 8. Visual evidence

- `bridge-door-states.png` — closed, partial, open and sign approach.
- `installed-doors.png` — all new door assemblies.
- `closed-door-indicators.png` — red-closed indicators and centre meeting.
- `wall-lettering-orientation.png` — A-3 readable on north and south walls.
- `door-map.png` — door locations/labels on the spaceship map.
- `after/01..17` — full-resolution Linux captures.
- `contact.png`, `door-test.txt`, `orientation-test.txt`, `tests.txt`,
  `tests-full.txt`, `layout.txt`.

## 9. Known limitations

- Native Windows visual/gameplay acceptance remains mandatory.
- Door leaves are collision segments; the decorative frame is not separately
  collidable.
- Hatchling confinement is a flag set by cocoon hatching and applies to the
  engineering room; test scenes deliberately clear it.
- Door 0 retains legacy aliases and the manual E path is active only when
  automatic doors are disabled (legacy tests).
- The CPU renderer still shows only the legacy corridor door.
- The sign font is the existing compact 5×7 font, not a new typography system.

## 10. Unresolved architectural decisions

- Whether to keep the automatic controller as a separate optional Glon file or
  fold it back into `doom.glon` if loader capacity is later increased.
- Whether future doors should use more than the current flat seven-field config
  (for example room/deck numbers) or remain deliberately minimal.
- Native Windows acceptance remains the final gate.
