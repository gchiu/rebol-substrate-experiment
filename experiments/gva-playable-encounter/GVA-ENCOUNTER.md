# GVA playable encounter

> **Experimental GVA-2 branch:** `gva-scuttlers-cocoons`, based on the accepted
> single-alien baseline `572c52e`. This branch adds two active scuttlers, two
> destructible cargo cocoons with shared-actor spawning, multi-contact scanner
> rendering and streamed AVP ambient music. The accepted single-alien baseline
> remains `572c52e`; this branch is not merged or tagged.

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

Accepted baseline `572c52e`: `gameplay.glon` is 250 lines / 8,734 bytes with
one adult actor. The experimental branch uses 489 lines / 16,755 bytes and a
five-slot actor table (adult, two active scuttlers, two reserve actors) plus two
cocoon records. It holds player health, ammo, weapon ownership, pickup
visibility, per-actor health/state/awareness/hit/attack/active fields, cocoon
state/health/timer/link, scenario result, switch and door position, music policy
and event flag blocks.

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
- Detection/pursuit: state 1 when Glon's distance/FOV/LOS policy is satisfied,
  or when gunfire/damage alerts the alien; host follows the room-graph path to
  the player or the last known position.
- Attack: state 2 at close range when the player is visible in the facing cone;
  attack timer applies damage.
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

## Alien perception and proximity scanner

### Perception correction

Investigation found **no explicit player room-ID check** in the old GVA host.
The effect that looked room-restricted came from a 7 m `near` test plus a
line-of-sight check, with no facing/FOV model, no awareness memory, and no
hearing/damage alert. A visible player beyond 7 m through a doorway therefore
did not alert the alien until the player crossed that radius inside the cargo
bay. The corrected policy is distance + field of view + unobstructed 3D LOS, not
room membership.

Glon owns the thresholds and state:

- visual range `18 m`, total FOV `120 degrees`, hearing range `30 m`; these are
  Glon values (`detect-range`, `detect-fov`, `hearing-range` in centimetres),
  read by the host for its spatial query;
- native visibility = within range, player bearing within the alien's facing
  cone, and clear 3D segment from the alien's eye to the player's chest. This
  reuses the corrected 3D ray (walls/void, real object heights, door leaves at
  ray height);
- gunfire within hearing range raises awareness and records the player's current
  position as the last-known threat, even through a wall or closed door;
- taking damage immediately raises alertness and records the player position;
- Glon owns awareness (`0` unaware, `1` investigate, `2` alerted), detection
  reason (`visual`, `gunfire`, `damage`, `lost`), alien state, attack timing and
  result;
- when visual contact is lost while alerted, Glon enters investigate and the
  host walks the room-graph path to the last known point; arrival is signalled
  back to Glon, which returns to patrol;
- visual recovery returns the alien to alerted pursuit. The host turns the
  actor toward the current target while moving and toward the player in attack.
- Pursuit works through connected rooms and open doorways; closed doors, walls
  and solid equipment block the visual query.

Diagnostics (F3) now show detection distance, visual range, FOV half-angle and
bearing, in-range/in-FOV/LOS flags, awareness, reason, scanner contact and the
existing hitscan detail. Evidence is under `evidence/screens/gva-percept-*`.

### AVP proximity scanner port

The earlier AVP motion tracker was recovered from
`experiments/glon-doom/doom-host.c` (`tracker_blip`, `tracker_contacts`,
`tracker_contact_xy`, `gl_draw_tracker`) and
`G5M-INVESTIGATION.md`. Its appearance is reproduced in the raylib HUD:
fixed dark panel, green/amber range/door bar, circular ring, crosshair, centre
tick and a green/red contact blip; no contact shows a small dark centre dot.
The original 700-unit range is preserved as `700/64 = 10.94 m`
(`scanner-range=1094` cm). The original tracker was all-around proximity with
contacts within range and no LOS/FOV filter; that rule is retained for the
scanner, separate from visual perception. Door-blocked paths turn the bar
amber. The blip uses player-view side/depth, so the original directional
indication is preserved.

Glon owns `scanner-detected`; the host supplies the 3D actor positions, range
test and directional values, and renders the panel. GVA has one living alien
rather than the AVP adult plus three scuttlers, so one contact is shown. The
scanner is placed above the preserved health panel because AVP's bottom-left
position would overlap GVA health. No tracker image or audio asset existed in
the recovered AVP source; the HUD is vector-drawn and no new artwork/audio was
added.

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
8. fire from the cargo approach to trigger hearing, then verify the alien enters
   combat, turns toward the player, and the combat objective is active;
9. let the alien kill the player, then restart with R-equivalent input;
10. repeat the route, fire four native hit queries, achieve victory;
11. restart and verify door/switch/pickup initial state restored.

See `evidence/tests/gva-e2e.txt` and
`evidence/tests/gva-windows-e2e.txt`.

## GVA-2 scuttlers, cocoons and music (experimental)

Recovered from AVP G6h/G6j: 64x32 directional scuttler frames, 128x128 cocoon
frames, health 50/damage 25/speed 4 AVP units per tick, 0.75 m lunge, eight-second
cocoon alert and 48-tick hatch, two-hit destructible cocoons, and the 33-second
Freesound ambience. GVA adaptation: floor-anchored billboards in true 3D,
per-actor floor collision/AABBs, shared 18 m/120 degree/30 m perception, shared
room-graph pursuit and shared hitscan. Two scuttlers start active; two cargo
cocoons can spawn reserve actors 3/4.

The recovered scuttler lunge was visual/timing only (no player damage), and no
scuttler-specific sound asset was recovered; neither behaviour nor sound was
invented. The scanner now draws every living actor contact independently within
10.94 m, with AVP styling and no LOS filter. Victory requires all hostile actors,
not room entry. Music is streamed through raylib and paused/resumed by Glon's
`music-on` policy.

GVA-2 verification: Linux/Windows `--gva-test`, `--gva-multi-test` and
`--gva-e2e` pass; multi tests cover simultaneous scanner contacts, multi-actor
hearing, scuttler pursuit through the graph, overlapping nearest-hit selection,
independent death, dead-contact removal, cocoon activation/hatch/destruction,
lunge timing, all-hostile victory and restart. Frozen S1, architecture, object,
material and grid regressions pass.

GVA-2 metrics: Linux 41.590 ms / 24.0 FPS, Glon tick 4,074,077 ns; Windows
20.418 ms / 49.0 FPS (90-frame bench), launcher bench 764.642 ms. Loader 51,844
cells (+2,864 from 48,980), heap high-water 35,168 unchanged; 5 x 84 B host
actor records; package 56,732,079 bytes / 223 files; executable 2,225,664 bytes.
The restored soundtrack is SHA-256 `679a6011...` (source `1280420e...`). The
memory map capacity was not enlarged.

## Measurements (host-dependent)

Linux WSLg/X11, 1280x720, MSAA 4x with perception and scanner:
- startup 1.204 s latest (observed 1.210-4.240 s; host load variable) including preparation;
- 180 stationary GVA frames: 29.617 ms / 33.8 FPS (observed 26.5-33.8);
- Glon tick including status read: 614,742 ns observed;
- collision query: 25.4 ns observed.

Packaged native Windows final package:
- no-argument launcher startup 690.129 ms bench (observed 581-1,491 ms);
- 180 stationary GVA frames: 16.945 ms / 59.0 FPS;
- Glon tick including status read: 402,794 ns observed;
- collision query: 30.8 ns observed.

Resources: 7 directional alien frames (367,512 B; two runtime mirrored variants),
legacy four-frame fallback still present (130,211 B), pulse-rifle image
(315,109 B), six audio clips (724,378 B), 11 QUOD PNGs (96,237 B). Retained
architecture host data is 4,168 B; Glon actor state is about 35 tagged cells
(~280 B) plus a small host interaction table. Loader is 48,980 cells and stable
over 10,000 ticks; heap high-water 35,168. Glon source 250 lines / 8,734 B;
native host 8,753 lines vs the GCS-12 baseline 6,887.

## Verification

Automated:
- acquisition and pickup proximity;
- native ray hit and miss;
- doorway fire through the open laboratory/cargo aperture, using the camera
  ray, actual spatial query and Glon damage event (not an injected hit event);
- closed-door blocked / open-door clear LOS, object-height and player-radius
  obstruction regression, including a cargo-doorway-edge shot that the old
  2D/player-radius LOS reported BLOCKED;
- visual detection through open bridge/lab and lab/cargo doorways; closed-door,
  wall and equipment concealment; outside-FOV rejection; gunfire hearing alert;
  damage alert from outside the room; pursuit through an open doorway; last-known
  investigation; visual loss/recovery; scanner range/direction;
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
  960x600, 1280x720 and 1920x1080;
- proximity-scanner rendered above health and checked against the AVP range,
  side/depth mapping, contact/no-contact and door-bar behaviour.

Actual Windows packaged launcher was run without arguments and captured the
bridge/cargo and winning HUD frames. Physical movement, aiming, audio and
gameplay feel remain owner verification, not automated acceptance.

## GVA-2 movement/audio/credits correction

Adult death leaves result 0, both scuttlers alive, the corpse non-solid and WASD
available. The movement freeze was a collision trap: a player already
overlapping a live actor/cocoon could not satisfy any small WASD destination.
The correction permits escape from an existing overlap without weakening
solid collision. Dormant/alerted/hatching cocoons now explicitly block victory;
a cocoon is resolved by destruction or by killing its hatched actor. F3 reports
player position, result, movement mask, active/alive counts, unresolved cocoons
and audio state.

The original AVP soundtrack is restored byte-for-byte (`ambient_loop.wav`,
SHA-256 `679a6011...`): "Alien Spaceship Interior Ambience 04 Sci-Fi Engine Hum &
Electronics", Tommaso Motteran, Freesound 873687, CC BY 4.0. AVP played it with
gain 3.0 at 60% volume (~1.08 effective). GVA had used 0.30 with a -30 dBFS
source; runtime instrumentation showed device/load/update/playing all working,
so gain was the verified cause. Raylib now uses 1.80, with `M` toggle, `N`
reference volume, `--gva-music-test`, streamed looping, restart without stream
duplication and exit cleanup.

The original AVP credits are restored verbatim, with verified soundtrack/asset
attribution added. `C` opens/closes the credits overlay during play or from the
win/loss screen. See `GVA-2-MOVEMENT-AUDIO-CREDITS.md`.

## GVA-2 clicking-sound correction

The repetitive click was not music or a scuttler behaviour. `gva_shot.damage`
retained the last hit value across frames, so `cargo_impact.wav` was retriggered
every idle frame after a hit. The audio trace showed impact with actor/state and
timestamp each frame; idle frames now emit nothing. `gva_shot.damage` is reset to
zero whenever the player is not firing. No sound asset changed. See
`GVA-2-CLICK-CORRECTION.md` and `evidence/tests/gva-click-*-fix.txt`. Music was
checked independently with M muted.

## Known limitations

- Reload is not implemented; 24 rounds are sufficient for one alien.
- Alien hit/death visuals reuse tinted idle/attack art; no authored death frames. The added hitmarker is HUD feedback, not new character art.
- Alien patrol and navigation use cargo-bay waypoints and room-graph portal
  targets; this is not a general navmesh or crowd system. Last-known
  investigation uses the same room-graph path.
- The proximity scanner retains AVP's all-around/no-LOS proximity rule, so it
  can show a contact through a wall while visual detection and awareness remain
  blocked. This is intentional and separate from perception.
- The host executes patrol/pursuit movement using collision; Glon owns states
  and combat outcomes.
- Door/interaction is one reusable GVA door with two jamb-mounted controls (one
  per approach side); component capacity remains one door, not 180.
- Native audio playback is verified loaded and triggered; acoustic latency and
  mix are not physically measured.
- Linux WSLg timing is substantially slower than native Windows and is not a
  cross-platform performance claim.
- GVA-2: scuttler lunge remains visual/timing only, matching the recovered AVP
  implementation; no scuttler-specific sound was recovered.
- GVA-2: cocoons use the accepted AVP artwork; the accepted G6j.3 feet
  limitation remains. Two cocoons/two reserve actors are an adaptation of the
  G6j three-cocoon layout.
- Physical Windows gameplay acceptance is pending.

No push, merge, tag or deployment.
