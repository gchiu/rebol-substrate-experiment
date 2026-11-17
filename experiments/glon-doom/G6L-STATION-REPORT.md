# G6L — repaired space-station extension

Status: **EXPERIMENTAL; automated checks and Linux traversal pass; native Windows
visual/gameplay acceptance pending.** No push, merge, tag or release.

- Branch: `glon-avp-g6l-station`
- Baseline: accepted G6k `d2a2248`
- Code/assets/evidence commit: `5126047eb41007f62abc5f5fe876ad19a8617154`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows exe: `dist/g6l/windows/doom.exe`, 8,228,864 bytes
- SHA-256: `4fb6c79e955a3e6e5da85b06ba6e8adee138730463cd12b7daba7ad1dd04ad8d`

## 1. Root causes of the failed G6L

### False navigation confidence

The previous `g6l-station-test` called `doom/check-all` directly at selected
points. That proves only isolated point clearance. It bypasses the normal
`doom/move-x/y` route, object collision, door use and traversal sequencing. It
also did not verify that the route from the original playable area remained
connected end-to-end.

A real movement test reveals the difference: from the spawn route the player
stops at **x≈1016** in the east corridor against a foreground object/cocoon
until transient objects are cleared. The new portals themselves were open; the
old probes could pass while the actual exploration route was untested. The
new regression test now walks the normal movement/collision path and verifies
the loop. Gameplay objects/AI were not changed; clearing them is only for the
deterministic geometry traversal test.

### Cramped architecture

The previous extension squeezed two 192-unit-wide rooms into the void span with
a central `x=960` partition, a `y=640` partition and 128-wide openings. The
result read as a maze of thin partitions rather than spacecraft rooms.

### Unrealistic windows

The previous windows were flat dark panes with procedural square stars and a
flat planet, mounted on a full front plate. They had no sourced imagery, no
real recess/reveal depth and no convincing frame/support treatment. The front
plate also occluded much of the pane in places, producing a blank grey panel.

## 2. Repaired architecture

Accepted G6k is retained:

- engineering room `x=128..768, y=128..640`
- east corridor `x=768..1280, y=256..384`
- north corridor `x=1152..1280, y=384..1024`

Two large new spaces replace the partition maze:

- **south observation room** `x=128..768, y=640..1024` (640 × 384)
- **west machine hall** `x=768..1152, y=384..1024` (384 × 640)

Three **160-unit-wide framed portals**:

| Connection | Portal |
|---|---|
| engineering room → south observation room | `y=640, x=560..720` |
| south observation room → west machine hall | `x=768, y=704..864` |
| west machine hall → north corridor | `x=1152, y=704..864` |

Loop: engineering room → east corridor → north corridor → west hall → south
observation room → engineering room. There are no internal partitions in the
two new rooms.

Visual structure now includes thick portal jambs/lintels, corner columns, wall
base trim, ceiling beams/fixtures, orange guide strips, window reveals and
framed windows. Collision remains axis-aligned and explicit in `doom.glon`.
No S1/ABI, geometry vertex/linedef, door, entity, weapon, AI or memory-layout
change.

## 3. Observation-window scenery

Fresh copies from the supplied `space.zip` are under
`experiments/glon-doom/assets/space/source/`. Converted raw 24-bit textures:

- `planet.rgb` 512×256 — planet-facing crop
- `space-wide.rgb` 768×256 — wide scene with planet/nebula
- `space-dust.rgb` 768×256 — nebula + 42% deep-field blend

All four source images are used; the dust texture is a composite of nebula and
deep-field. The renderer loads the raw files through the existing texture path
(`gl_upload_space`) with `GL_CLAMP_TO_EDGE`; there is no tiling.

Reusable window component in `doom-host.c`:

- `gl_observation_window_x/y`
- textured glass quad with full-window UV (window aspect matches texture aspect)
- 18-unit recess / 16-unit thick frame and reveal
- steel mullions and structural supports
- yellow/olive trim kept to small structural accents, not oversized panels

Windows:

| Wall | Opening | Texture |
|---|---|---|
| south-room west `x=128` | `y=760..920, z=32..112` | planet |
| south-room south `y=1024` | `x=300..540, z=32..112` | wide scene |
| west-hall north `y=1024` | `x=820..1060, z=32..112` | nebula/deep-field dust |

The west-orientation window and the two y-facing windows use different
compositions. Walls at `x=128` and `y=1024` remain solid and collidable:
these are observation surfaces, not passages.

## 4. Traversal evidence

`--g6l-traversal-test` uses the normal movement and collision system, starting
from the original room after opening the existing door:

```
east corridor:        1256,320  angle=0
north corridor:       1256,760  angle=64
west hall:            1056,760  angle=128  valid=1
south observation:     656,760  angle=128  valid=1
back in engineering:   656,600  angle=192  valid=1
```

It visits both new rooms, passes all three portals and completes the loop back
to the original area. Foreground objects/scuttlers are cleared only to isolate
geometry collision; no AI or gameplay behaviour was changed.

Additional regression: `--g6l-station-test` verifies 10 solid/open collision
points, including both new window walls.

## 5. Visual evidence

50 Linux captures were inspected:

- south observation room and west machine hall at normal eye height
- engineering→south portal, south→west portal, west→north entry
- all three observation windows at room distance
- close views of window frame/recess and portal depth
- accepted G6k east/north corridor views

Evidence:

- `evidence/g6l/station-views.png`
- `evidence/g6l/observation-windows.png`
- `evidence/g6l/entrances-and-structure.png`
- `evidence/g6l/accepted-corridor-check.png`
- `evidence/g6l/after/01..50`
- `evidence/g6l/layout.txt`, `traversal.txt`, `tests.txt`, `README.md`
- copies under `dist/g6l/evidence/g6l/`

## 6. Tests

Passed:

- `--self-test`
- `--collision-probe-test`
- `--g6l-station-test`
- `--g6l-traversal-test`
- `--entrance-test`
- `--g6i2-gameplay-test`
- `--cocoon-test`
- `--stationary-test`
- `--multi-alien-test`
- `--combat-test`
- `python3 tests/check_space_assets.py`
- `./check-frozen-s1.sh`
- `python3 tools/gen_cocoon_sprites.py --check` (earlier in this worktree)

`--g6l-station-test`, `--g6l-traversal-test` and the space-asset check are added
to the Makefile test list. Full `make test` was not run to completion in this
pass; the relevant targets above were run individually. No failures were seen.

## 7. Limitations

- Native Windows visual/gameplay acceptance remains mandatory; this report does
  not declare G6L complete.
- Observation windows are solid-wall textured panes, not true parallax holes.
- The traversal test clears transient gameplay actors to isolate geometry;
  normal play still requires dealing with the existing cocoon/enemy gameplay.
- The windows use converted static textures, not a live 3D skybox.
- The large rooms intentionally reuse the existing industrial panel language;
  repeated panel bays remain a G6k visual trait.

## 8. Changed files and build

Primary changes:

- `experiments/glon-doom/doom.glon` — repaired collision layout/portals
- `experiments/glon-doom/doom-host.c` — two rooms, portals, windows, textures,
  traversal test, shots
- `experiments/glon-doom/Makefile` — G6L and asset tests
- `experiments/glon-doom/assets/space/*` — source artwork and raw textures
- `experiments/glon-doom/tests/check_space_assets.py`
- `experiments/glon-doom/evidence/g6l/*`
- `MEMORY.md` / OpenViking records after this report

Commit: `5126047eb41007f62abc5f5fe876ad19a8617154`

Windows launcher:
`dist/g6l/windows/run-g6l.bat`
Windows exe:
`dist/g6l/windows/doom.exe`
SHA-256:
`4fb6c79e955a3e6e5da85b06ba6e8adee138730463cd12b7daba7ad1dd04ad8d`
