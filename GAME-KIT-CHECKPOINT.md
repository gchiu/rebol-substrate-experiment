# Game Kit checkpoint

Status: **parked for future use**. No active game-development milestone is
running. No push, merge, tag, release or deployment was performed.

- Worktree: `/mnt/d/repos/glon-worktrees/glon-game-kit-gk0`
- Branch: `glon-game-kit-gk0`
- Last feature commit before this checkpoint: `76e5481`
  (`fix: improve corpse credits and keyboard aiming`)
- Checkpoint documentation is committed immediately after that feature commit;
  use `git rev-parse HEAD` for the current clean HEAD.
- Preserved baseline: `/mnt/d/repos/glon-worktrees/glon-gva-playable-encounter`
  on branch `gva-scuttlers-cocoons`, commit `f134b45`.

## Current working game

The playable GVA encounter is a seven-room spaceship scenario implemented in
Glon with a native raylib host. It includes:

- Bridge/laboratory/cargo route, one operable door with jamb controls, seven
  rooms, six connections and imported QUOD geometry/textures.
- Pulse rifle, four shots to kill the adult alien, player health/damage, win/loss
  results and restart.
- Adult alien patrol, detection/FOV/LOS, pursuit, attack, hit reaction and
  death; two independent scuttlers and two cocoons that can wake and hatch.
- Cocoon hit feedback, health tint, destruction, no post-destruction blocking,
  and scanner behaviour.
- Low-poly 3D adult corpse: segmented torso/ribs, elongated skull/jaw, dorsal
  tubes, tail, asymmetric limbs and contact shadow. Dead actors are
  non-blocking, leave the scanner and are restored by restart.
- Health pack (25, cap 100), ammunition pickup (12, cap 48), repeatable medical
  station (30, cap 100), inventory counts and restart restoration.
- Readable credits: bundled DejaVu Sans, opaque background, wrapped text,
  Up/Down/mouse-wheel scrolling; `C` toggles.
- Configurable Game Kit action map: WASD move; Left/Right arrows turn;
  Up/Down arrows look; mouse-look also available; Space fire; left mouse
  alternative fire; E interact; R restart; C credits; M music; N reference
  volume; F3 diagnostics; Esc exit. F is retired.
- Frame-time-independent arrow turning/looking at documented defaults of
  110/80 deg/s, overridable with `GVA_TURN_SPEED`/`GVA_LOOK_SPEED`. Arrow input
  suppresses mouse deltas while held; a deadzone/clamp handles touchpad drift.

Glon owns gameplay policy/state and data amounts. The native host owns spatial
queries, collision/LOS/navigation, input bindings, rendering/animation, audio,
HUD/credits drawing and packaging. See `GLON-GAME-KIT.md` for the proposed
reusable `gk/*` vocabulary and ownership boundary.

## Source and build

Important paths:

- `experiments/gva-playable-encounter/host/glon_raylib_host.c` — GVA host:
  world, camera/input, rendering, creatures, cocoons, items, HUD, credits,
  diagnostics and GVA tests.
- `experiments/gva-playable-encounter/gameplay.glon` — Glon gameplay state and
  policy.
- `experiments/gva-playable-encounter/specs/spaceship-quod.glon` — scene entry.
- `experiments/gva-playable-encounter/scenes/cargo-quod.gcs` — scene/material
  definition.
- `experiments/gva-playable-encounter/assets/` — alien, scuttler, cocoon,
  weapon, audio, QUOD and font assets.
- `GLON-ARCHITECTURE-MEMORY.md` — authoritative architecture/decision record.
- `MEMORY.md` — dated project history.
- `GLON-GAME-KIT.md`, `GAME-KIT-CAPABILITY-MATRIX.md`,
  `GAME-KIT-EXAMPLES.md`, `GAME-KIT-AUTHORING-EXPERIMENT.md` and `README-GK.md`
  — Game Kit contract, capability matrix, examples, authoring record and run
  notes.
- `experiments/gva-playable-encounter/evidence/screens/` and
  `evidence/windows/` — Linux and packaged-Windows screenshots.
- `experiments/gva-playable-encounter/evidence/tests/` — regression logs. The
  latest correction logs are `gk1-physical-corr-*`.

Linux build:

```sh
cd /mnt/d/repos/glon-worktrees/glon-game-kit-gk0/experiments/gva-playable-encounter/host
make
```

The Makefile expects raylib 5.5 at
`/tmp/glon-raylib-build/raylib-5.5/src` by default. Override with
`RAYLIB_SRC=/path/to/raylib-5.5/src` and `RAYLIB_LIB=...` if the build cache is
absent.

Linux run:

```sh
cd /mnt/d/repos/glon-worktrees/glon-game-kit-gk0/experiments/gva-playable-encounter
export GLON_ROOT=/mnt/d/repos/glon-worktrees/glon-game-kit-gk0
export GCS9_MATERIALS=$PWD/scenes/cargo-quod.gcs
host/build/glon-gcs11 --gva specs/spaceship-quod.glon
```

Windows package build:

```sh
cd /mnt/d/repos/glon-worktrees/glon-game-kit-gk0/experiments/gva-playable-encounter/host
./build-windows-gva.sh
```

The script requires Zig at
`/home/graham/.cache/glon-g6d/zig-linux-x86_64-0.13.0/zig` by default
(`ZIG=/path/to/zig` overrides) and a cached raylib 5.5 Windows archive under
`/tmp/raylib-win` (it downloads the archive if absent). The generated package is
ignored by Git: `experiments/gva-playable-encounter/dist/`.

Windows launcher: `experiments/gva-playable-encounter/dist/windows/gva/run-gk1.bat`
(alias `run-gva.bat`). It is self-contained, stages `glon-root`, and takes no
arguments.

## Last passing verification

Linux:

- `--gva-test`, `--gva-multi-test`, `--gva-e2e`;
- architecture, object, material, grid and GVA ray tests;
- GVA music and click tests;
- `check-frozen-s1.sh`.

Packaged Windows:

- `--gva-test`, `--gva-multi-test`, `--gva-e2e`;
- `--gva-music-test`, `--gva-click-test`;
- screenshots captured from the packaged executable.

Tests cover item pickup/caps/consumption/restart, action mapping, keyboard
frame independence and mouse suppression, diagonal movement while turning,
keyboard-only aim/fire, adult/scuttler/cocoon states, cocoon damage/feedback,
dead-actor scanner/non-blocking behaviour, door interactions, LOS, scanner,
audio and full e2e victory/death/restart.

Performance from the final correction run:

- Linux: `26.966 ms`, `37.1 FPS`; Glon tick `2,956,881 ns` (180-frame bench).
- Windows: `19.190 ms`, `52.1 FPS` (90-frame bench); tick `3,000,352 ns`.
- Loader stable at `52,420` (`52,470` in test harness); heap high-water
  `35,168`.
- Glon `561` lines / `19,398 B`; host `10,431` lines.
- Windows package `70,228,363 B` / `245` files; executable `2,251,776 B`.
- No managed memory-map enlargement; frozen S1 unchanged. Corpse geometry
  draws only in state 4; credits draw only while open.

## Known limitations and unimplemented features

- The latest corpse, readable credits and keyboard turn/look changes have
  **automated Linux/Windows verification but still need physical acceptance**.
- No skeletal/death animation system; the corpse is a static low-poly model.
- One weapon: no weapon switching, reload, ammo types, projectiles or
  explosions; no armour.
- One adult species plus scuttlers; no additional species or species descriptor
  system.
- No stairs, lifts, multi-deck navigation, keys, locks, terminals, mission
  trigger scheduler or gameplay save/checkpoints.
- No declarative HUD; HUD layout is fixed in the native host.
- Game Kit `gk/*` vocabulary is a proposed stable interface; current reference
  names remain `gva/*`.
- GVA scene positions, actor slots, item placements, cocoon positions and
  several presentation constants are reference-specific.
- Physical input feel, corpse appearance, credits readability and touchpad
  behaviour remain subjective acceptance items.

## Physical acceptance still outstanding

The project owner still needs to play the packaged Windows build and confirm:

- corpse appearance from front/side and during the fatal transition;
- credits readability and scrolling at the normal window size;
- keyboard-only turning/aiming/firing and simultaneous WASD/turn on the
  notebook touchpad setup.

Use the packaged Windows evidence under
`experiments/gva-playable-encounter/evidence/windows/` as the starting visual
reference. Do not start a new milestone until physical acceptance is explicit.

## Recommended starting point for future development

1. Read this file, then `README-GK.md`, `GLON-GAME-KIT.md`,
   `GAME-KIT-CAPABILITY-MATRIX.md` and the GK entries in
   `GLON-ARCHITECTURE-MEMORY.md`.
2. Check out `glon-game-kit-gk0` at the checkpoint HEAD and verify
   `git status --short` is empty.
3. Run the Linux/Frozen checks and rebuild/test the packaged Windows launcher
   before changing anything.
4. Obtain physical acceptance of the latest corpse, credits and keyboard work.
5. Resume with one explicitly approved Game Kit capability at a time; keep the
   GVA-2 baseline and all worktrees/branches preserved.

No push, merge, tag, release or deployment. The Game Kit is parked until
explicit resumption.
