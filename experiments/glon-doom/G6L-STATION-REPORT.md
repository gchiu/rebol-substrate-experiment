# G6L — space-station extension

Status: **EXPERIMENTAL; automated checks pass; native Windows visual acceptance pending.**
No push, merge, tag or release.

- Branch: `glon-avp-g6l-station`, based on accepted G6k `d2a2248`
- Code/evidence commit: `f6e0766b299c9d82cd68d1689df1bffb7c45cf0e`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows exe: `dist/g6l/windows/doom.exe`, 8,225,280 bytes
- SHA-256: `d9bc23dae0b50ee57d1cbfa6329a96619fb408a7ee3c47cd7df1de66719d9400`

## 1. Layout

The accepted G6k room, east corridor and north corridor are retained. A compact
west wing now occupies the former companion/void span `x=768..1152,
y=384..1024`:

- lower machine room: `x=768..960, y=384..640`
- upper observation room: `x=768..960, y=640..1024`
- junction / hall: `x=960..1152, y=384..1024`

Four 128-unit openings connect it:

| Connection | Opening |
|---|---|
| north corridor → hall | `x=1152, y=704..832` |
| hall → lower room | `x=960, y=480..608` |
| hall → upper room | `x=960, y=800..928` |
| lower room ↔ upper room | `y=640, x=840..936` |

This gives a loop: room → east corridor → north corridor → hall → lower/upper
rooms → room link → hall. The lower/upper rooms are not dead ends, and no room
is isolated. A test-only top-down description is in `evidence/g6l/layout.txt`.

## 2. Observation windows

Two visual panes sit in the upper room’s exterior walls:

- north wall `y=1024`, `x=800..920`, `z=32..96`
- west wall `x=768`, `y=760..900`, `z=32..96`

They are recessed frames with a dark space pane, procedural stars, a faint
nebula and a small planet. No new bitmap asset or skybox system was added.

The walls and collision at `y=1024` and `x=768` remain solid; these are
observation panes, not holes. The player cannot walk into space, and no
window introduces a collision gap.

## 3. Implementation

### Glon collision

`experiments/glon-doom/doom.glon`:

- split the north-corridor west wall at `x=1152` into `y=384..704` and
  `y=832..1024`, opening the branch;
- added the west-wing outer/partition collision segments:
  - `x=768, y=640..1024`
  - `y=1024, x=768..1152`
  - `x=960, y=384..480, 608..800, 928..1024`
  - `y=640, x=768..840, 936..960`

No S1, ABI, door, entity, weapon, AI or memory-layout change.

### Host visuals

`experiments/glon-doom/doom-host.c`:

- `gl_walls` extended from 11 to 19 boundary/partition walls for the west wing.
- `gl_north_wall()` classifies the new `x=768`, `x=960`, `y=640` and `y=1024`
  walls with the established `GT_ART_PANEL` material.
- `gl_north_corridor()` now dresses the west wing using the existing ceiling
  panels, fixtures, guides, ribs and trim.
- The accepted G6k north-corridor left-wall ribs/base trim are kept except in
  the new `y=704..832` opening.
- `gl_space_window_x/y()` add the two framed observation panes.
- `--gl-g6k-shots` now includes 16–28 for the new rooms, entry, loop and
  windows.

No `doom.glon` geometry vertices/linedefs changed; the new walls are collision/
visual segments within the existing world rectangle. No new bitmap assets or
material abstractions were added.

## 4. Tests and results

Passed:

- `--self-test`
- `--collision-probe-test`
- `--g6l-station-test` (20 solid/open probes, including entry and loop)
- `--entrance-test`
- `--g6i2-gameplay-test`
- `--cocoon-test`
- `--stationary-test`
- `--multi-alien-test`
- `--combat-test`
- `./check-frozen-s1.sh` (`f90496c…`)
- `python3 tools/gen_cocoon_sprites.py --check`

`--g6l-station-test` was added to the Makefile test list. It verifies both solid
partition/window walls and clear paths through the four openings.

Not run to completion: `make test` as a whole. No failure was emitted; the
individual relevant targets above were run directly.

## 5. Visual checks

I inspected 28 rendered Linux OpenGL/D3D12 views:

- lower machine room, upper observation room, hall and entry;
- lower/upper east openings, room link and entry junction;
- both windows at close and normal distance.

The windows visibly show a dark star field with a planet, not a wall texture.
The new walls use the accepted rusty panel/vent family. The windows have frames
and no visible z-fighting or holes. The new rooms are lit by the existing
ceiling fixture style and remain navigable.

Evidence:

- `evidence/g6l/station-views.png`
- `evidence/g6l/observation-windows.png`
- `evidence/g6l/openings-and-junctions.png`
- `evidence/g6l/accepted-corridor-check.png`
- `evidence/g6l/after/01..28`
- `evidence/g6l/tests.txt`, `layout.txt`, `README.md`
- Copies under `dist/g6l/evidence/g6l/`

## 6. Limitations

- Native Windows visual acceptance is still required; the captures above are
  Linux renders.
- The observation windows are wall-mounted visual panes, not true parallax
  apertures. Stars/planet are procedural quads in the existing renderer.
- Adding the branch required the intentional opening in the accepted north
  corridor’s left wall at `y=704..832`; the rest of the G6k corridor treatment
  is retained.
- Wall bays are regular/repeated by design, consistent with G6k.
- Full `make test` was not completed in this run; no failures were seen in the
  targeted tests.

## 7. Status

Awaiting native Windows inspection. The build is experimental and must not be
treated as accepted or released.
