# GVA playable encounter

## Baseline and scope

- Branch/worktree: `gva-playable-encounter`, based on accepted GCS-12 rendering
  correction `475612a`.
- Seven-room spaceship, architecture, object placements, rendering and materials
  are unchanged.
- No lighting probes, further texture research, material refinement,
  architectural expansion, Android, level editor, custom character system,
  procedural audio, frozen-S1, parser, evaluator, GC or memory-map change.
- GCS-12 remains an accepted baseline in its own worktree; GCS-13 remains parked.

## Actor and weapon vocabulary

`gameplay.glon` is 182 lines / 6,389 bytes. It holds player health, ammo, weapon
ownership, pickup visibility, alien health/state, attack/hit/fire timers,
scenario result, switch and door position, and a small event flag block. State
storage is approximately 27 tagged cells (about 216 bytes), plus the Glon source.

The rifle is semi-automatic with an eight-tick cooldown, 24 starting rounds, 25
damage per hit and no reload. Firing consumes a round on a Glon `gva-fire` flag;
the host supplies a native ray/hit boolean. Misses still consume ammunition.
Alien attacks use a 60-tick cooldown and 10 damage.

The native host provides:
- WASD/mouse movement and existing room/object collision;
- native 3D ray/sphere hit query and segment line-of-sight;
- room-graph next-portal query for pursuit;
- collision-safe alien movement and patrol execution;
- sprite selection, audio playback and HUD rendering.

## Encounter states

- Patrol: alien state 6, walks cargo-bay patrol points.
- Idle: state 0 after losing a pursuit.
- Detection/pursuit: state 1 when native proximity and line-of-sight flags are
  true; host follows the next room-graph portal or the player.
- Attack: state 2 at close range with line-of-sight; attack timer applies damage.
- Hit reaction: state 3 for 12 ticks, tinted sprite.
- Death: state 4; 25-damage hits from four rounds reach zero health. Result 1.
- Player death: result 2 after health reaches zero.
- Restart: `R` resets Glon state, player spawn, alien spawn, patrol index, door
  and switch; no world rebuild.

The bridge/laboratory door is closed initially. The bridge wall switch toggles
it; the host supplies only proximity/input and collision, while `gameplay.glon`
owns the switch and door target. This is one interactive component, not a
restored component-capacity claim.

## Measurements (host-dependent)

Linux WSLg/X11, 1280x720, MSAA 4x:
- startup 1.783 s including material/imported-object preparation;
- 180 stationary GVA frames: 29.728 ms average / 33.6 FPS;
- Glon tick including status read: 325,416-589,372 ns observed;
- collision query: 34.5-46.5 ns observed.

Packaged native Windows:
- no-argument launcher startup 739.018 ms warm / 970.603 ms latest (observed 657-1,176 ms, including cold start);
- 180 stationary GVA frames: 17.447 ms average / 57.3 FPS;
- Glon tick including status read: 377,954-453,236 ns observed;
- collision query: 41.5-47.3 ns observed.

Resources: 4 alien frames (130,211 B), pulse-rifle image (315,109 B), four audio
clips (424,302 B), 11 QUOD PNGs (96,237 B). Retained architectural host data
reported by the existing baseline is 4,168 B; the GVA field/actor state is
approximately 216 B plus the Glon program. Loader remains 48,308 cells before
and after 10,000 ticks in the automated test; managed heap high-water is 35,168
cells. See `evidence/tests/gva-gameplay.txt` and
`evidence/windows/launcher-noargs-cargo.txt`.

## Verification

Automated:
- acquisition and pickup proximity;
- native ray hit and miss;
- miss and hit ammunition consumption;
- alien damage and four-hit victory;
- player death and result;
- restart after victory and death;
- switch proximity, closed door collision, door opening;
- patrol/collision query;
- loader stability over 10,000 ticks;
- architecture/object registration hashes, material test, 100-room grid and
  frozen S1.

Actual Windows packaged launcher was run without arguments and captured the
bridge/cargo and winning HUD frames. Physical movement, aiming, audio and
gameplay feel remain owner verification, not automated acceptance.

## Known limitations

- Reload is not implemented; 24 rounds are sufficient for one alien.
- Alien hit/death visuals reuse tinted idle/attack art; no authored death frames.
- Alien patrol and navigation use cargo-bay waypoints and room-graph portal
  targets; this is not a general navmesh or crowd system.
- The host executes patrol/pursuit movement using collision; Glon owns states
  and combat outcomes.
- Door/switch is one GVA-specific interactive prop; component capacity remains
  unchanged.
- Native audio playback is verified loaded and triggered; acoustic latency and
  mix are not physically measured.
- Linux WSLg timing is substantially slower than native Windows and is not a
  cross-platform performance claim.
- Physical Windows gameplay acceptance is pending.

No push, merge, tag or deployment.
