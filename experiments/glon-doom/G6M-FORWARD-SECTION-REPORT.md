# G6M — spaceship forward section

Status: **EXPERIMENTAL; Linux automated checks, traversal, evidence and Windows
cross-build complete; native Windows visual/gameplay acceptance pending.**
No push, merge, tag or release.

- Branch: `glon-avp-g6m-forward`
- Baseline: G6L repair `cee126a` (`glon-avp-g6l-station`)
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows exe: `dist/g6m/windows/doom.exe`, 8,275,968 bytes
- SHA-256: `eb1039bd1644a69972d57b36fdbc5410c7232d4b47b251468bd94c74df57ef95`
- Launcher: `dist/g6m/windows/run-g6m.bat`

## 1. Implemented deck

Orientation is `+X` forward/bow, `+Y` starboard, `-Y` port, `+Z` up. The
original spawn still faces `+X`. The old east-corridor end is now the forward
throat into a wider central access corridor.

| Space | Clear bounds | Size |
|---|---|---|
| Central access corridor | `x=1280..2144, y=224..416` | 864 × 192 |
| Communications | `x=1376..1760, y=-192..224` | 384 × 416 |
| Crew quarters | `x=1760..2144, y=-192..224` | 384 × 416 |
| Medical bay | `x=1376..1760, y=416..832` | 384 × 416 |
| Engineering control | `x=1760..2144, y=416..832` | 384 × 416 |
| Bridge / flight deck | `x=2144..2784, y=64..576` | 640 × 512 |

Existing G6k/G6L spaces, spawn, door, cocoon and alien gameplay are retained.
The expanded world is `x=128..2784, y=-192..1024`; floor and ceiling planes
were extended to that rectangle.

Portals:

| Connection | Opening |
|---|---|
| G6L east corridor → central access | `x=1280, y=256..384` |
| Central → communications | `y=224, x=1488..1648` |
| Central → crew quarters | `y=224, x=1872..2032` |
| Central → medical bay | `y=416, x=1488..1648` |
| Central → engineering control | `y=416, x=1872..2032` |
| Central → bridge | `x=2144, y=224..416` |

Observation windows: bridge forward `x=2784, y=192..432`, crew `y=-192,
x=1888..2048`, medical `y=832, x=1504..1664`. Existing G6L windows are
unchanged.

## 2. Construction recipes

G6M adds a reusable kit rather than five bespoke rooms. The implemented
recipes and their dimensions are in `G6M-CONSTRUCTION-RECIPES.md`; the main
entry points are `g6m_room_shell`, `g6m_corridor`, `gl_portal_x/y`,
`gl_observation_window_x/y`, `g6m_screen_x/y`, `g6m_console_x/y`,
`g6m_ceiling_light`, `g6m_bunk`, `g6m_locker`, `g6m_med_bed` and
`g6m_med_cabinet`.

Every room uses the same shell recipe and a style palette: bridge (cool blue),
communications (blue/teal), crew (warm amber), medical (white/teal) and
engineering control (orange industrial).

## 3. Render/collision consistency

The renderer wall table `gl_walls[]` now has 36 entries: the accepted G6L
walls plus 20 G6M walls. The old `x=1280, y=256..384` wall was removed to
open the forward throat; the accepted `x=1280, y=384..1024` wall remains.

Glon has the same 20 segments in two compact tables:

- `doom/check-forward` — called once from `doom/check-all`;
- `doom/los-forward` — called once from `doom/los`.

`doom/seg` and `doom/los-seg` are the shared axis-aligned segment primitives.
The evaluator's 512-form block limit required the forward tables to be
separate from the accepted `check-all` and `los` bodies.

`tests/check_g6m_layout.py` parses all three tables and asserts they are
identical, that all six portals are open, and that the new walls stay inside
the expanded world. It passes.

## 4. Traversal evidence

`--g6m-traversal-test` starts from the original spawn, walks through the
existing door/east corridor, enters the central access corridor, reaches the
bridge, returns and visits every new room, then returns to the original spawn.
It uses normal forward movement and collision; it does not teleport. Scuttlers
are cleared on each test tick only to isolate geometry; the living gameplay
path is unchanged.

```
central corridor:      1304,320 angle=0
bridge:                2344,320 angle=0
central corridor:      1568,320 angle=128
communications:        1568,-160 angle=192
crew quarters:         1952,-160 angle=192
medical bay:           1568,800 angle=64
engineering control:   1952,608 angle=64
engineering room:       592,320 angle=128
original spawn:         320,320 angle=128
```

`--g6m-station-test` adds 31 collision probes covering every new room, wall,
portal, the bridge and retained G6L clear areas. It passes.

## 5. Visual evidence

28 Linux OpenGL/D3D12 captures at 960×600 were inspected. Evidence is under
`experiments/glon-doom/evidence/g6m/`:

- `layout.png`, `layout.txt` — G6M deck plan and route;
- `spaceship-map.png` — whole built spaceship through G6M, with hull context;
- `after/01-forward-entry.png` … `28-comms-wide.png`;
- room contact sheets: `bridge-views.png`, `comms-views.png`,
  `crew-views.png`, `medical-views.png`,
  `engineering-control-views.png`, `corridors-views.png`;
- `contact-1.png` … `contact-4.png`;
- `reference-vs-g6m.png` — supplied references beside the Linux captures;
- `traversal.txt`, `station-probes.txt`, `tests.txt`, `tests-full.txt`.

The implemented rooms are deliberately low-poly texture-composed
interpretations of the references, not reproductions of the photoreal concept
images. The bridge has a forward space viewport, command dais, three seats and
console banks; communications has display walls, radar and console banks;
crew quarters has bunks, lockers, table and a space viewport; medical has
beds, cabinets, teal wall panels, a cross and a planet viewport; engineering
control has a glowing reactor core, console banks and overhead pipes.

## 6. Tests and build

Full `make test` passed with exit 0, including:

- `check_g6m_layout.py`, `check_space_assets.py`;
- `--self-test`, `--g6m-station-test`, `--g6m-traversal-test`;
- retained G6L station/traversal, entrance, collision, gameplay, cocoon,
  stationary, multi-alien, combat, door-sync and corpse-stability tests;
- audio, SFX, audio E2E and frozen-S1 checks.

Windows cross-build: `dist/g6m/windows/`, packaged by
`experiments/glon-doom/build-g6m-windows.sh`. It contains `doom.exe`,
`SDL2.dll`, `run-g6m.bat`, the Glon files, door/space/audio assets and
`dist/g6m/evidence/g6m/`. The exe was not run natively.

## 7. Limitations

- Native Windows visual/gameplay acceptance remains mandatory; this report
  does not declare G6M complete.
- Furniture remains visual-only (no object collision), as in the accepted
  G5t/G6L renderer-side room detail.
- The windows are textured solid panes, not parallax/3D openings.
- The new rooms reuse the existing industrial material language and are
  intentionally stylised rather than photoreal.
- The forward section adds 20 collision/LOS walls and five rooms of renderer
  geometry; no performance benchmark was requested or recorded.
