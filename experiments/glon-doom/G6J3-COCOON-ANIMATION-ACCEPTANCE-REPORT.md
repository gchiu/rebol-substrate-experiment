# G6j.3 — cocoon animation correction, acceptance and closure

Status: **ACCEPTED development milestone (human-verified native Windows
appearance); NOT a release.**

- Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6j3-cocoon-experiment`
- Branch: `glon-avp-g6j3-cocoon-experiment`
- Baseline artwork commit: `81c28adc7d2d1d19618c6df3872acd0456943be6`
- Accepted correction commit: `728c0b5f231537fb7fea3657cab4dca5e95461c0`
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows executable: `dist/g6j3/windows/doom.exe`, 8,208,896 bytes
- SHA-256: `19f37296d26e9d55b3458bf4e489725b5013dd11cb9933321fecbb5d3dd6e600`
- Launcher: `dist/g6j3/windows/run-g6j3.bat`

The published G6j.2 release and all earlier worktrees/builds are untouched. No
merge, push, tag, release, publication or deployment was performed.

## 1. Root causes established

The earlier investigation was limited to the HATCHING frames and therefore
missed a separate alert/pulse defect.

1. **Incomplete pulse frames.** `pulse2` and `pulse3` were cropped: visible
   widths were 82 px and 71 px versus 107 px for `pulse1`. Their right side was
   missing. The game could therefore show a half cocoon before hatching.
2. **Compressed hatching frames.** `hatch1` and `hatch3` were 105 px high with
   top y=23, versus 118 px/top y=10 for the surrounding closed-shell frames.
   These caused abrupt height/silhouette drops in `hatch0 -> hatch1` and
   `hatch2 -> hatch3`.
3. **Incorrect floor anchor.** `gl_billboard()` computes
   `zb = -below_ground * 64`. The old `below_ground=-0.12` placed the visible
   sprite bottom **7.68 game units above the floor**. The alpha bbox reaches the
   bottom row (127), so there was no transparent bottom margin justifying the
   gap; the roots hovered.

The earlier right-petal tone work was not the cause of the disappearing half and
did not resolve the primary animation defect.

## 2. Corrections

- Rebuilt `pulse2` from complete `pulse1` and `pulse3` from complete `pulse0`,
  retaining their brightness relationship and frame indices.
- Vertically restored `hatch1` and `hatch3` around the fixed root base to 118 px
  visible height, preserving width, order, timing and the intended opening.
- Changed the cocoon floor anchor to **-0.01** (visible bottom about **0.64 game
  units** above the floor), verified from normal, close, elevated and oblique
  views without sinking or z-fighting.
- Regenerated `cocoon_sprites.h` from the authoritative 128x128 RGBA PNGs.
- Added `tools/refine_cocoon_animation.py`; the earlier
  `tools/refine_cocoon_g6j3.py` and `tools/gen_cocoon_sprites.py` remain in the
  repository.

No cocoon position, frame index, timing, state transition, collision, spawning,
renderer geometry or gameplay rule was changed.

## 3. Verification

Automated checks run on this worktree:

- `./build/doom --cocoon-test` — **PASSED**
- `./build/doom --self-test` — **PASSED**
- `./check-frozen-s1.sh` — **PASSED** at `f90496c…`
- `python3 tools/gen_cocoon_sprites.py --check` — **OK**
- Complete fixed-camera hatching and isolated-frame captures — completed

Evidence (untracked experiment evidence under `dist/`):

- `dist/g6j3/evidence/animation/contact-sheet.png`
- `dist/g6j3/evidence/animation/cocoon-frames.gif`
- `dist/g6j3/evidence/animation/c2-opening-contact.png`
- `dist/g6j3/evidence/animation/c2-opening-sequence.gif`
- `dist/g6j3/evidence/animation/frame-metrics.csv`
- `dist/g6j3/evidence/anchor/pulse-before-after.png`
- `dist/g6j3/evidence/anchor/anchor-{normal,close,elevated,oblique}-before-after.png`

Earlier diagnostic commits remain part of the branch history:
`a72b1d4`, `1226e70`, `dd9fea1`, `ca34fd7`.

## 4. Human acceptance

The user inspected the native Windows build and confirmed that the principal
cocoon animation defect is fixed:

- the disappearing half-shell no longer occurs;
- the incomplete pulse frames are repaired;
- the compressed hatching frames are corrected;
- the vertical floor anchor adjustment is accepted.

This acceptance is specific to the cocoon correction. It does **not** claim that
every cocoon rendering detail is perfect, and automated tests are not a
substitute for native visual inspection.

## 5. Known cosmetic limitation (accepted, deferred)

The cocoon feet retain a slightly disconnected appearance. This is cosmetic,
does not justify further work now, and is explicitly deferred by the user.
It is not a reason to reopen G6j.3 or start another cocoon refinement.

Residual items for future awareness only: intended `hatch4..hatch7` opening
variation, the deliberately subtle `hatch7` right petal, and tiny detached alpha
specks in the pulse frames.

## 6. Release and next-milestone discipline

G6j.3 is accepted as a development milestone, not as authorization to publish a
release. The existing published G6j.2 release remains untouched. There is no tag
for this acceptance.

Recommended next milestone (proposal only, not implemented): add a bounded
player damage/defeat loop so living adult and scuttler attacks can reduce player
health, kill the player and reset deterministically. This addresses the largest
remaining gameplay gap: enemies currently chase and animate attacks, but cannot
produce a defeat state. Scope, tests and capacity implications must be proposed
and approved before implementation.
