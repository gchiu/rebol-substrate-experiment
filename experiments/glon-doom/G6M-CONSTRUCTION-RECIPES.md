# G6M construction recipes

Status: **implemented and used by the G6M forward section.** Experimental
branch only; no push, merge, tag or release.

This is the checked-in construction kit for rooms, corridors, portals, screens,
consoles and furniture. G6M does not contain five bespoke room implementations:
the five rooms share the same shell, portal, lighting, screen and furniture
recipes.

## 1. Deck conventions

- World: `+X` forward/bow, `+Y` starboard, `-Y` port, `+Z` up.
- The original spawn `(320,320)` faces `+X`.
- Expanded world rectangle: `x=128..2784`, `y=-192..1024`, `z=0..128`.
- Clear room span used by G6M: `384 × 416`.
- Central access corridor: `864 × 192` (`x=1280..2144`, `y=224..416`).
- Bridge: `640 × 512` (`x=2144..2784`, `y=64..576`).
- Door/portal clear opening: `160` wide, `116` high.
- Wall visuals are 12 units thick at corners/returns; collision is a
  zero-thickness boundary line, as in the accepted G6k/G6L layout.
- Furniture is placed against walls, leaving a 160-wide clear lane through
  each portal. Furniture remains visual-only, matching the accepted G5t/G6L
  limitation.

## 2. Renderer recipes

All recipes are in `experiments/glon-doom/doom-host.c`.

| Recipe | Implementation | Dimensions / rule |
|---|---|---|
| Room shell | `g6m_room_shell(x0,y0,x1,y1,style,light)` | floor inset 10; 122-unit ceiling grid; ceiling beams every 146; 12×12 corner posts; base trim 7..11; lights every 132; five style palettes (bridge, comms, crew, medical, engineering) |
| Central corridor | `g6m_corridor(light)` | 864×192; 128-unit ceiling bays; beams every 128; ribs every 64; light pairs every 160; two overhead conduits; wall bays split around the four room portals |
| Portal | `gl_portal_x/y(pos,a,b,dir)` | 16-deep reveal; 9-thick jamb; 116 clear height; 7 floor threshold; 2-unit inner trim |
| Observation window | `gl_observation_window_x/y(wall,a,b,z1,z2,dir,tex)` | 18-deep recess; 16-thick frame; glazing `z=32..112`; central mullions; wall remains solid/collidable |
| Screen | `g6m_screen_x/y(wall,a,b,z1,z2,dir,r,g,b)` | 2.6-deep bezel; screen face `z=43..95`; additive glow plus scanlines on the room-facing surface |
| Console | `g6m_console_x/y(wall,a,b,dir,accent,light)` | 30 deep; 29-high body; 33..35 sloped top; keys `z=14..18`; screen above |
| Ceiling light | `g6m_ceiling_light(x,y,r,g,b,light)` | 44×24 housing; 36×18 lens at `z=126`; glow at `z=119.5` |
| Chair | `g6m_chair(x,y,r,g,b)` | 22-wide seat, 43-high back, pedestal and floor glow |
| Bridge command seat | inline G6M recipe | 46-wide seat, 58-high back/headrest, armrests, pedestal |
| Bunk | `g6m_bunk(wall,y0,y1,dir)` | two 36-deep berths at `z=18` and `z=56`; ladder rungs |
| Locker | `g6m_locker(wall,y0,y1,dir)` | 20-deep locker bank, 92 high |
| Medical bed | `g6m_med_bed(x,y)` | 40×76 frame, mattress, head unit, vitals screen, floor glow |
| Medical cabinet | `g6m_med_cabinet(wall,y0,y1,dir)` | 20-deep, 86-high bank with teal drawers |
| Reactor control core | inline G6M recipe | 36-radius base, 30-radius orange core, dark bands, radial light bars, floor glow |

## 3. Collision and LOS recipes

Glon remains authoritative for movement and line of sight.

- `doom/seg(x,y,r,x0,y0,x1,y1)` — one ordered axis-aligned wall segment.
- `doom/check-forward(x,y,r)` — the 20 G6M wall segments, called once from
  `doom/check-all`.
- `doom/los-seg(x1,y1,x2,y2)` — one LOS wall segment.
- `doom/los-forward()` — the same 20 segments, called once from `doom/los`.

`doom/check-all` and `doom/los` are split into separate functions because the
evaluator has a 512-form block limit. The forward tables are deliberately kept
out of the accepted function bodies.

The 20 G6M wall segments are the same coordinates in:

1. `gl_walls[]` with material 4 (panel) or 5 (bulkhead);
2. `doom/check-forward`;
3. `doom/los-forward`.

`experiments/glon-doom/tests/check_g6m_layout.py` asserts that the three sets
are identical and that all six G6M portals remain open. This is the guard
against render/collision drift.

## 4. Adding another room or corridor

1. Choose room bounds on the `+X` forward axis and add the solid boundary
   lines to `gl_walls[]` (material 4 or 5).
2. Add exactly the same lines to `doom/check-forward` and
   `doom/los-forward`. Do not add a line across an intended opening.
3. Cut a 160-wide portal with `gl_portal_x/y`; keep the wall segments split
   around the opening.
4. Call `g6m_room_shell` with one of the five style palettes.
5. Add screens/consoles/bunks/beds only against walls. Keep the 160-wide
   portal centreline clear of furniture.
6. Add a screenshot pose and a traversal leg in `doom-host.c`.
7. Run:
   - `python3 tests/check_g6m_layout.py`
   - `./build/doom --g6m-station-test`
   - `./build/doom --g6m-traversal-test`
   - `make test`

## 5. G6M recipe use

| Space | Style | Furniture recipes |
|---|---|---|
| Central access corridor | corridor | wall bays, ribs, conduits, paired lights, six portal frames |
| Bridge / flight deck | 0 | forward viewport, command dais, three command seats, forward console row, north/south consoles, ceiling beams |
| Communications | 1 | west/east console banks, north display wall, circular radar, chairs, cable trays |
| Crew quarters | 2 | four bunk berths, lockers, table/chairs, port viewport, warm ceiling lights |
| Medical bay | 3 | three beds, two cabinet banks, wall screens, surgical light, planet viewport, medical cross |
| Engineering control | 4 | reactor core, four console banks, south display wall, overhead pipes, warm hazard glow |

## 6. Limits

- Furniture has no object collision; only the 20 bulkheads are solid.
- Screens and glows are renderer-side emissive surfaces, not dynamic lights.
- The room shells reuse the existing industrial panel, floor, ceiling, space
  and atlas textures; no new bitmap assets were added for G6M.
- The bridge viewport and the crew/medical windows are textured solid panes,
  not parallax openings.

## 7. G6N automatic blast-door extension

G6N added one reusable door component on top of the room/portal recipes.

- Canonical configuration: `g6n_doors[]` in `doom-host.c`.
- Injected into Glon as one flat `doom/doors` block plus a mutable
  `doom/door-state` block (`open`, `target`, `timer` per door).
- Automatic controller: `experiments/glon-doom/g6n-auto.glon`, loaded only
  when automatic doors are enabled.
- Shared accessors: `doom/d-field`, `doom/d-open?`, `doom/d-target?`,
  `doom/d-timer?`.
- Shared leaf collision/LOS: `doom/door-leaf`, `doom/check-door`,
  `doom/los-door`; both use the same travel calculation:
  `travel = width * open / 128`.
- Shared renderer: `g6n_auto_door` / `gl_auto_doors`, with the existing
  `GT_DOOR_LEFT`/`GT_DOOR_RIGHT` artwork.
- Shared signage: `g6n_sign_axis` and `gl_sign_text_3d`; four principal wall
  orientations are covered by `--g6n-orientation-test`.

To add another door, add one row to `g6n_doors[]`:

```
{axis, position, start, end, proximity, speed, delay, initial,
 side, corridor_depth, room_depth, edge, "LABEL"}
```

For axis-1 side-room doors, `side=-1` means the room is on the negative
side of the wall (north/top), `side=+1` means the room is on the positive side.
`corridor_depth` is the deliberate approach depth into the corridor,
`room_depth` preserves activation from inside the room, and `edge` is the
lateral margin beyond the clear opening. G6N.1 uses `72`, `420` and `8`.

The corridor is 192 wide, so a 72-unit approach depth leaves the centre
pass-by lane untriggered. Axis-0 doors use the circular `proximity` radius.

increase `G6N_DOOR_COUNT`, add the adjacent screenshot pose, and run:

```
./build/doom --g6n-door-test
./build/doom --g6n-orientation-test
make test
```

No new door mechanism, collision function or sign function is required. The
door collision and LOS automatically use the new row's opening width.

Door 0 (`ENGINEERING`) keeps the accepted `door-open`/`door-target` variables
as compatibility aliases. The old manual E behavior remains available when
automatic doors are disabled for legacy tests.

Audio uses one event per state transition (`sfx_auto_door_event`). Opening and
closing have distinct per-door tags, so starting a closing sound does not stop
an opening hiss that is still playing. The voice pool is 16, enough for all
seven doors to have independent open/close events.

### G6N leaf/LOS rule

For a door with clear span `start..end`, `mid=(start+end)/2` and
`travel=(end-start)*open/128`:

- leaf 1 occupies `start .. mid-travel`;
- leaf 2 occupies `mid+travel .. end`.

At `open=0` the leaves meet and cover the full portal. At `open=64` both spans
are empty. The same two spans feed collision, LOS and the visible panels.

### G6N signage rule

`g6n_sign_axis(face)` returns the screen-right world axis:

| Face | Viewer side | Axis |
|---|---|---|
| N | y < wall | +X |
| S | y > wall | -X |
| W | x < wall | -Y |
| E | x > wall | +Y |

Door signs are drawn on both faces with the matching axis. G6M wall skins use
the same rule implicitly by drawing both faces with opposite U order.
