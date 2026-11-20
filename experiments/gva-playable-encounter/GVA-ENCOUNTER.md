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

## Door correction and reusable interaction component

The original GVA switch existed as a rendered generic plate but was not beside
the door. It was placed at bridge `(-5,-2)` at `y=1.2`, while the bridge/
laboratory door is at `(0,-7.75)` with a 2.6 m aperture; the separation was
about 7.6 m. The interaction radius was 2.2 m and the HUD only queried that
switch, so a player standing at the door saw no prompt. The plate also had no
door-side mount or open/closed indication. Increasing the radius would not
have fixed the missing visible control.

GVA now has a reusable `GvaInteraction` component vocabulary in the host:
type (`pickup`/`door`), id, position, normal axis/face, radius, and the same
position used for both rendering and nearest-interaction selection. Door
controls are derived from the door connection, not bridge coordinates:

- one panel on each approach side of the door, mounted on the inner edge of the
  jamb at approximately `1.35 m` chest height; the bridge-side and
  laboratory-side controls are separate, not four decorative panels;
- panel orientation follows the door normal; the narrow plate uses the QUOD
  control material role (10), with a recessed button and red/green status lamp;
- red = closed/opening toward closed, green = open/opening;
- the host renders and selects the nearest accessible component; the
  interaction approach point is derived from the door opening so the jamb
  control remains reachable without walking into the frame; Glon owns the
  permitted action through `gva-door-toggle`. The old decorative GVA switch is
  not instantiated.

The door itself keeps the existing visible sliding-leaf animation, collision
and Glon state machine. `door_open`/`door_target` drive collision and panel
colour. Door open/close uses existing CC0 `door_open.wav`/`door_close.wav`.
A host doorway-occupancy query feeds `gva-door-blocked`/`gva-door-clear`; Glon
keeps the door open when the player is in the aperture.

Contextual prompts are exact and selected by nearest component:

- `[E] PICK UP PULSE RIFLE`
- `[E] OPEN DOOR`
- `[E] CLOSE DOOR`

Prompts clear when the nearest component leaves range. Objectives are
Glon-owned: `Locate and acquire the pulse rifle.` -> `Proceed to the cargo bay.`
-> `Eliminate the alien.` Health/ammo/crosshair/victory/failure/restart remain.

## Alien directional presentation

The recurring side-shuffle was a presentation defect, not lateral movement:
the GVA host had copied only four front/idle/attack images from AVP and always
used a camera-facing billboard, so the walking pair could show a frontal pose
while the alien moved sideways. AVP's directional selection and heading update
were not carried into GVA.

GVA now keeps an actor heading in the host, updated from the actual patrol/
pursuit travel vector and pointed at the player in attack. The same heading is
compared with the camera-to-alien bearing to select the existing directional
set: `front1/front2`, `threeq`, `side` (mirrored for the opposite side),
`rear`, `idle`, or `attack`. A pure selector is unit-tested for front, both
sides, rear and attack. Glon still owns state, detection, attack timing and all
movement decisions.

Limitation: the supplied directional set has two frontal approach frames, but
only one three-quarter, one side and one rear frame. Those directions therefore
have no true walk cycle and the rear retreat is a static pose; the smallest
practical correction is to generate matched side/rear walk pairs, not to speed
up or conceal the existing frames.

## HUD and muzzle-flash presentation

HUD arrangement: health bottom left, ammunition bottom right with large
numerals and a dark translucent backing, crosshair centred, objective in the
unobtrusive upper centre, and contextual prompts lower centre. The weapon is
drawn before the HUD and kept left of the ammunition block. Zero ammunition is
shown as red `00`.

The muzzle attachment is the visible barrel opening in the current
`pulse-rifle-hands.png` at native pixel `(188, 96)` of `768x406`; its full
texture is used by `DrawTexturePro` with no crop, flip or rotation, so this maps
directly to normalized `(0.24479, 0.23645)`. The transparent bounding box is
`(3,19)-(756,406)`; the point is inside the rendered barrel, not on the
transparent margin. Annotated evidence is
`evidence/muzzle/weapon-annotated.png`. The earlier `(0.035, 0.660)` point was
on the supporting forearm and is rejected.

`gva_weapon_rect()` defines the same scaled/recoiled destination used to draw
the weapon; `gva_muzzle_point()` transforms the native attachment through that
rectangle, including the 16 px recoil offset. The 80 ms flash therefore follows
scale, recoil and window resize. The old `(0.78w, 0.58h)` screen coordinate was
unrelated to the barrel. The attachment is tested at 960x600, 1280x720 and
1920x1080; `evidence/muzzle/before-after.png` compares the rejected and
accepted rendered flash. F3 (or `GVA_DIAG=1`) continuously marks the attachment
and shows the diagnostic shot overlay.

## Weapon damage and crosshair consistency

The previous failure was in obstruction, not damage amount or range. `gva_los`
sampled movement colliders with `PLAYER_RADIUS` and every object as if it were a
full-height wall. A player standing near a crate/wall or just inside a doorway
therefore began the LOS sample inside the inflated collider, so every shot was
reported blocked even though the alien was visible. The fix casts a 3D ray from
the player's camera/eye origin to the alien's actual AABB: walls/void are
sampled at the ray point, objects use their real height and footprint without
the player radius, and closed door leaves/frames block only at the ray's actual
height. Open jamb apertures clear. The hit volume is a 1.30 x 1.80 x 1.30 m AABB
matching the rendered 1.8 m billboard; this replaced a sphere that missed the
head/feet, rather than increasing range or damage. The hitscan remains the
camera/crosshair ray; the muzzle attachment is presentation only and is never
used as the shot origin. A hitmarker and the existing impact sound/tint provide
success feedback.

The diagnostic overlay (`F3`) shows alien health/state, the AABB volume, the
hitscan ray, intersection, distance, first obstruction, result
(HIT/MISS/BLOCKED/OUT OF RANGE), damage delivered and the continuous muzzle
attachment point. `--gva-ray-test` prints the same results for fixed probe
positions. Evidence includes doorway, cargo, close, beside and wall-blocked
firing captures.

## Player-facing complete verification

`--gva-e2e` walks the player with the normal `try_move` collision path and uses
the normal `gva_update_conditions` interaction/fire inputs. It does not set
player position or door state directly. Linux and packaged Windows pass:

1. start on the bridge with objective 0;
2. walk to the rifle and select its prompt, press E, acquire it, objective 1;
3. leave range and verify the prompt clears;
4. walk to the visible bridge-side door panel, select it, press E, observe
   target/open 64 and cleared door collision;
5. walk through the doorway into the laboratory;
6. operate the laboratory-side panel, close and reopen the door;
7. navigate through the cargo portal into the cargo bay;
8. detect the alien, enter the combat objective, and verify pursuit heading
   faces the player;
9. let the alien kill the player, then restart with R-equivalent input;
10. repeat the route, fire four native hit queries, achieve victory;
11. restart and verify door/switch/pickup initial state restored.

See `evidence/tests/gva-e2e.txt` and
`evidence/tests/gva-windows-e2e.txt`.

## Measurements (host-dependent)

Linux WSLg/X11, 1280x720, MSAA 4x after the four corrections:
- startup 1.864 s latest (observed 1.210-2.643 s) including preparation;
- 180 stationary GVA frames: 33.341 ms / 30.0 FPS;
- Glon tick including status read: 357,987 ns observed;
- collision query: 41.9 ns observed.

Packaged native Windows final package:
- no-argument launcher startup 581.728 ms bench (observed 581-1,025 ms);
- 180 stationary GVA frames: 16.844 ms / 59.4 FPS;
- Glon tick including status read: 325,962 ns observed;
- collision query: 33.4 ns observed.

Resources: 7 directional alien frames (367,512 B; two runtime mirrored variants),
legacy four-frame fallback still present (130,211 B), pulse-rifle image
(315,109 B), six audio clips (724,378 B), 11 QUOD PNGs (96,237 B). Retained
architecture host data is 4,168 B; Glon actor state is about 27 tagged cells
(~216 B) plus a small host interaction table. Loader is 48,516 cells and stable
over 10,000 ticks; heap high-water 35,168. Glon source 195 lines / 6,787 B;
native host 8,410 lines vs the GCS-12 baseline 6,887.

## Verification

Automated:
- acquisition and pickup proximity;
- native ray hit and miss;
- doorway fire through the open laboratory/cargo aperture, using the camera
  ray, actual spatial query and Glon damage event (not an injected hit event);
- closed-door blocked / open-door clear LOS, object-height and player-radius
  obstruction regression, including a cargo-doorway-edge shot that the old
  2D/player-radius LOS reported BLOCKED;
- miss and hit ammunition consumption;
- alien damage and four-hit victory;
- player death and result;
- restart after victory and death;
- switch proximity, closed door collision, door opening;
- patrol/collision query;
- loader stability over 10,000 ticks;
- architecture/object registration hashes, material test, 100-room grid and
  frozen S1;
- directional frame selection and native-pixel muzzle anchor at three
  resolutions;
- HUD zero-ammunition rendering, hitmarker and captured firing frames at
  960x600, 1280x720 and 1920x1080.

Actual Windows packaged launcher was run without arguments and captured the
bridge/cargo and winning HUD frames. Physical movement, aiming, audio and
gameplay feel remain owner verification, not automated acceptance.

## Known limitations

- Reload is not implemented; 24 rounds are sufficient for one alien.
- Alien hit/death visuals reuse tinted idle/attack art; no authored death frames. The added hitmarker is HUD feedback, not new character art.
- Alien patrol and navigation use cargo-bay waypoints and room-graph portal
  targets; this is not a general navmesh or crowd system.
- The host executes patrol/pursuit movement using collision; Glon owns states
  and combat outcomes.
- Door/interaction is one reusable GVA door with two jamb-mounted controls (one
  per approach side); component capacity remains one door, not 180.
- Native audio playback is verified loaded and triggered; acoustic latency and
  mix are not physically measured.
- Linux WSLg timing is substantially slower than native Windows and is not a
  cross-platform performance claim.
- Physical Windows gameplay acceptance is pending.

No push, merge, tag or deployment.
