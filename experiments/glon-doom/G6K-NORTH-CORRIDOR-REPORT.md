# G6k — north corridor completion

Status: **RIGHT AND FAR WALLS CORRECTED; NATIVE WINDOWS ACCEPTANCE PENDING.**
Experimental branch only; no release.

- Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6k-corridor`
- Branch: `glon-avp-g6k-corridor`
- Baseline: accepted G6j.3 closure `18d204a49f11014a4476b3f72e1e112e55a49209`
- Left/base correction: `637aa1ff3af984425d46371c693418a3fcbb59ac`
- Right/far correction: `486f855242eae0698aad090575d2ab8d3a4bf985`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2`
- Windows exe: `dist/g6k/windows/doom.exe`, 8,218,112 bytes
- SHA-256: `69ecc279ed22721436b9b52055345f9ef049a240719582c1682a8e631eaa2eff`

G6j.3 and the published G6j.2 release were not modified. No merge, push, tag,
publication or deployment.

## 1. Actual corridor and surfaces

The native screenshot’s corridor is the **x=1152..1280** space, not the
previously painted x=768..1152 companion span:

| Surface | Geometry | Previous result | Cause |
|---|---|---|---|
| Left wall | `x=1152`, `y=384..1024` | Correct rusty panels | Matched `x0==x1==1152` and got `GT_ART_PANEL` |
| Right wall | `x=1280`, `y=384..1024` | Blue-grey service, white fasteners, yellow rectangles | Not classified; base `gl_wall` used `GT_SERVICE` |
| Far wall | `y=1024`, `x=1152..1280` | Blue-grey service | Endpoints have different X, so the X-side tests failed; no Y-end test existed |

The left wall was correct because it alone matched the old side-wall
classification. The right and far walls were still the shared base surfaces,
not overlays or missing textures.

## 2. Exact corrections

`486f855`, `experiments/glon-doom/doom-host.c` only:

- **`gl_walls`** is split from 10 to 11 entries. The shared east boundary
  `x=1280, y=256..1024` is split at `y=384`:
  - `{1280,256,1280,384,3}` remains the accepted east-corridor segment;
  - `{1280,384,1280,1024,3}` becomes the north-corridor right wall.
- The base-wall loop now draws 11 walls.
- **`gl_north_wall()`** additionally classifies:
  - `x0==x1==1280` (right wall);
  - `y0==y1==1024` (far wall).
- **`g6k_corridor_shots()`** adds four actual-corridor diagnostics:
  - `12-corridor-left`, `13-corridor-right`,
  - `14-corridor-far`, `15-corridor-normal`.

No `doom.glon` change. No frozen S1/ABI change. No new assets, material system,
geometry, collision, door, cocoon, lighting or gameplay change. Floor and
ceiling were not modified.

## 3. Verification and actual results

- `--self-test`: **PASSED**
- `--cocoon-test`: **PASSED**
- `--collision-probe-test`: **PASSED**
- `--entrance-test`: **PASSED**
- `--g6i2-gameplay-test`: **PASSED**
- `./check-frozen-s1.sh`: **PASSED** (`f90496c…`)
- `python3 tools/gen_cocoon_sprites.py --check`: **OK**
- `--gl-g6k-shots`: all 15 poses completed
- Full `make test`: **not run to completion**; the previous attempt timed out at
  10 minutes in an unrelated long IDM test. No failure was emitted.

The accepted east view differs by a **3×150-pixel vertical edge** at
`x=358..361, y=209..359` against the last accepted state. This is the shared
far corner where the newly corrected north-corridor right wall becomes visible;
the east corridor field and material are otherwise unchanged. `07-east-north-wall`
is pixel-identical.

## 4. Visual evidence and inspection

I inspected these images directly:

- `evidence/g6k/after/12-corridor-left.png`: left wall is rusty, framed,
  recessed vent panel; no blue service texture.
- `evidence/g6k/after/13-corridor-right.png`: right wall is the same industrial
  panel family; no white fasteners or yellow rectangles.
- `evidence/g6k/after/14-corridor-far.png`: far wall is panel artwork; left and
  right walls remain consistent.
- `evidence/g6k/after/15-corridor-normal.png`: normal corridor view shows all
  three surfaces in the industrial material.
- `evidence/g6k/corridor-left-right-far-normal.png`: four-view montage.
- `evidence/g6k/native-before-vs-after-right-far.png`: the human Windows
  rejection (right and far blue) beside the repaired right and far views.
- `evidence/g6k/native/before-right-far-blue.png`: the authoritative before
  screenshot.

In the reviewed after images the blue-grey/white-fastener/yellow-rectangle motif
is gone from the actual corridor’s left, right and far walls. The close views
show the repeated panel bays; this remains a regular composition like the
existing east corridor.

**Native Windows has not been inspected after this correction.** The after
images are Linux OpenGL/D3D12 captures. Final acceptance remains with the human
Windows test.

## 5. Remaining limitations

- Native Windows visual acceptance is pending; G6k must not be declared complete
  until the new build is inspected there.
- The wall bays are regular and repeated, consistent with the existing east
  corridor.
- The 3×150-pixel shared-corner change is intentional because the corrected
  north right wall is now visible at that corner.
