# GVA - playable spaceship encounter

Experimental gameplay worktree branched from accepted GCS-12 correction
`475612a`. This is a separate worktree; GCS-12 and GCS-13 are preserved
elsewhere. GCS-13 lighting probes are parked and are not part of this work.

The `glon-game-kit-gk0` branch extends accepted GVA-2 with the first reusable
Game Kit demonstration: Space/LMB action firing, a health pack, ammunition
pickup, medical station, inventory counts and a configurable action map. The
accepted GVA-2 baseline remains on `gva-scuttlers-cocoons`. `C` opens credits;
the recovered AVP soundtrack plays at its corrected level. See
`GLON-GAME-KIT.md`, `GAME-KIT-CAPABILITY-MATRIX.md`,
`GAME-KIT-EXAMPLES.md`, `GAME-KIT-AUTHORING-EXPERIMENT.md` and `README-GK.md`.

## Run

Linux:

```sh
export GLON_ROOT=/path/to/glon-gva-playable-encounter
export GCS9_MATERIALS=$GLON_ROOT/experiments/gva-playable-encounter/scenes/cargo-quod.gcs
host/build/glon-gcs11 --gva specs/spaceship-quod.glon
```

The packaged Windows launcher is:

`experiments/gva-playable-encounter/dist/windows/gva/run-gva.bat`

The launcher is self-contained and takes no arguments. It stages
`glon-root`, the GCS-12 QUOD material assets, the GCS-11 imported-object assets,
and the GVA spec/scene/actor/weapon/audio assets.

## Encounter

1. Start on the bridge.
2. The pulse rifle is on the bridge deck to the right of the central consoles.
   Stand near it and press `E` to acquire it.
3. The bridge/laboratory door starts closed. One visible control is mounted
   directly on each side of the door jamb at chest height, with a red closed
   indicator. Approach a panel; `[E] OPEN DOOR` appears at the bottom of the
   screen. Press `E`.
4. Go bridge -> laboratory -> cargo. The adult alien patrols the cargo bay,
   accompanied by two independent scuttlers. Two cocoons can wake and hatch a
   reserve scuttler; shoot a cocoon twice to destroy it before it spawns. Panels
   on the laboratory side allow `[E] CLOSE DOOR` or reopening without trapping
   the player.
5. The alien detects by distance, facing/FOV and 3D line of sight; gunfire or
   damage alerts it from outside its room. It investigates the last known
   position when sight is lost, then attacks at close range. A proximity scanner
   above the health panel shows contacts inside the AVP-derived 10.94 m range.
6. Four rifle hits kill the alien. Alien attacks reduce player health.
7. `ALIEN DOWN` is success; `YOU DIED` is failure. Press `R` to restart either
   result.

Controls: `WASD` move, left/right arrows turn, up/down arrows look, mouse look
also available, `SPACE` primary fire, left mouse alternative fire, `E` interact,
`R` restart, `C` credits, `M` music toggle, `N` 1.80 music reference, `F3`
diagnostics, `Esc` exit. `F` is retired. In credits, up/down or the mouse wheel
scrolls. Turning/looking defaults to 110/80 deg/s and can be set with
`GVA_TURN_SPEED`/`GVA_LOOK_SPEED`. Keys are ignored for mouse-look while an
arrow key is held, with a small deadzone/clamp otherwise.

## Glon authority

`gameplay.glon` owns weapon acquisition, ammunition, fire cooldown, hit
resolution input, damage, player and alien health, actor states, detection
decisions, attack timing, scenario result, restart and switch/door interaction.
The native host supplies input edges, camera/ray queries, room/object collision,
the room-graph next-portal query, rendering, sprite animation selection, audio
playback and resource loading.

Alien states: `0` idle, `1` pursuit/detection, `2` attack, `3` hit reaction,
`4` death, `6` patrol. The host executes movement but does not choose the state.
Four rifle hits (25 damage each) kill the 100-health alien. Player health is 100
and an alien attack does 10 damage with a one-second cooldown.

## Reused capabilities and incompatibilities

Reused from GLON vs ALIEN (`glon-avp-g6f2`, accepted G6f.2): the pulse-rifle
image and behaviour vocabulary, alien directional idle/front/three-quarter/
side/rear/attack frames and their provenance, CC0 rifle/impact/shriek/thud audio, Glon-owned hitscan/ammo/damage
patterns, and the detection/pursuit/attack concepts.

The AVP SDL 320x200 span renderer, its Doom-style map and its SDL audio mixer
are not compatible with the accepted GCS-12 raylib 3D world. This work therefore
ports the gameplay vocabulary and assets to the GCS-12 host instead of reviving
the old renderer. AVP's one-room map geometry and fixed door/alien rules were not
reused as world logic. The GCS-12 architecture mode did not run its old
component state machine, so GVA adds one bridge/laboratory door and one bridge
switch through the GVA Glon program; it does not restore the 180-door component
capacity.

The AVP alien pack has no validated hit/death frame. GVA reuses the directional
idle/attack frames with tinting and scale reduction; this is recognisable
feedback, not a fully authored death animation. The directional set has only
one three-quarter, side and rear frame, so those directions have no walk cycle;
only the frontal approach alternates two frames.

## Verification status

Automated Linux and packaged Windows GVA tests pass: acquisition, miss/hit,
ammo, alien victory, player death, restart, jamb-mounted switch/door from both
sides, distance/FOV/3D-LOS perception, closed-door concealment, outside-FOV
rejection, gunfire/damage alerts, last-known investigation, pursuit through an
open doorway, visual loss/recovery, AVP-range proximity scanner, directional
frame selection, native-pixel muzzle anchor, loaders, HUD zero-ammo/hit
feedback, and doorway fire/damage/death through the actual camera ray and
spatial query. Architecture, objects, materials, grid and frozen S1 regressions
pass. Physical Windows gameplay acceptance by the project owner is still
required. See `GVA-ENCOUNTER.md` and `evidence/`.

No push, merge, tag or deployment.
