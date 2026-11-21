# GVA-2 experimental scuttlers, cocoons and music

Branch: `gva-scuttlers-cocoons`, based on accepted GVA `572c52e`.
This is an experimental integration branch; the accepted single-alien baseline
remains at `572c52e` and is not being merged or tagged. Movement, soundtrack and
credits corrections are recorded in `GVA-2-MOVEMENT-AUDIO-CREDITS.md`.

## Recovered AVP implementation

Sources inspected: AVP `experiments/glon-doom/doom.glon`,
`assets/scuttlers/scuttler_sheet.png`, `sprites/scuttlers_g6h/`,
`assets/cocoons/`, `assets/audio/ambient_loop.wav`, and the OpenViking G6h/G6j
records.

### Scuttler

- Appearance: 64x32 RGBA frames extracted from the owner-supplied animation
  sheet. Directional front/three-quarter/side/rear frames, six attack frames,
  four hit frames, six dying frames and a dead frame.
- Original G6h values: health 50, player-hit damage 25, speed 4 AVP units/tick
  (about 3.75 m/s), attack distance 48 AVP units (0.75 m), attack state six
  ticks.
- Detection/pursuit: G6h/G6h.2 scuttlers used bounded waypoints/room confinement
  and a shared LOS mask, not the later adult perception model. GVA reuses the
  accepted adult perception and room-graph navigation vocabulary for every
  actor; this is the required true-3D adaptation.
- Attack: the recovered AVP scuttler lunge was visual/timing only; AVP did not
  deliver player damage from scuttler attacks. GVA preserves that characteristic
  (state 2, six-tick lunge) and reports it rather than inventing damage.
- Sound: no scuttler-specific sound asset existed in the recovered AVP source.
  No replacement sound was invented.
- Death: state 4, dead frame, no further movement or scanner contact.

### Cocoon

- Original artwork: owner-supplied cocoon sheet, extracted 128x128 frames
  `dormant`, `pulse0..3`, `hatch0..7`, `hatched`, `destroyed`, `collapse0..2`,
  and `alert`. The accepted G6j.3 floor anchor/cosmetic feet limitation is
  preserved.
- Original lifecycle: dormant -> alerted (480 ticks/8 s) -> hatching
  (48 ticks) -> hatched and spawn; health 2; destruction cancels spawn.
- GVA adaptation: two cargo-bay cocoons, each linked to one shared actor slot.
  Cocoons are destructible by the same 3D hitscan. They are floor-anchored
  billboards, have player collision, and a ray AABB matching their visible
  1.4 m dimensions. State, timers, health and spawn policy are Glon-owned.
- AVP had three cocoons/scuttlers in G6j; GVA-2 uses two initial active
  scuttlers plus two reserve actors/cocoons to satisfy the requested initial
  two-scuttler experiment while retaining dynamic hatch-spawning.

## Shared actor vocabulary

The Glon actor table has five slots: adult slot 0, active scuttlers 1/2, and
reserve spawn slots 3/4. A single `gva/actor-step` function owns:

- health, damage state, state and hit/attack timers;
- awareness and detection reason;
- active/alive/dead state;
- attack state and player-damage timing (adult) or lunge timing (scuttler).

The host owns spatial queries, positions/headings, floor-anchored rendering,
last-known positions, animation selection, collision volumes, scanner
projection and audio. Positions/last-known state are per actor. All actors use
the same perception constants (18 m/120°/30 m), room graph, collision helpers,
hitscan and scanner range/policy. No separate native scuttler AI or cocoon
gameplay subsystem was added.

Inputs are explicit event bits: per-actor visible/heard/damaged/attack and
per-cocoon near/damaged, plus global done flags. Glon remains the behavioural
owner.

## Encounter, scanner and combat

- Two active scuttlers at different cargo locations plus the existing adult;
  two cargo cocoons can spawn reserve scuttlers.
- The scanner draws every living contact within 700 AVP units (10.94 m), with
  player-relative side/depth, independent updates, dead-contact removal and no
  LOS filter. Adult and scuttler blips retain the existing green/red styling;
  appearance/range are otherwise unchanged.
- Hitscan tests all living actor AABBs and destructible cocoon AABBs, chooses
  the nearest forward hit with 3D LOS, and delivers damage only to that target.
  Adult volume 1.3 x 1.85 m; scuttler volume 0.9 x 0.5 m; cocoon 1.4 m.
- Ammunition, muzzle alignment, recoil, hitmarker, impact audio and damage
  feedback are shared.
- Victory requires the adult, both active scuttlers, and any hatched reserves
  to be dead. Objective text is encounter-driven and does not require entering a
  specific room. Restart restores actors, cocoons, timers, objective, weapon and
  door state.

## Background music

`assets/audio/music/ambient_loop.wav` is the recovered 33.0 s AVP ambience
(Tommaso Motteran, Freesound 873687, CC BY 4.0). It is streamed with raylib
`Music`/`UpdateMusicStream`, loops seamlessly, is mixed at 0.30 under the
existing effects, starts once, and is paused/resumed by Glon's
`gva/music-on` policy. Restart never creates a second stream. The stream and
all assets are released on exit. Attribution is in `LICENSING-PROVENANCE.md`,
`assets/audio/music/SOURCE.txt` and `licenses/CC-BY-4.0.txt`.

## Verification

Linux `--gva-test`, `--gva-multi-test`, `--gva-e2e`, architecture, object,
material, grid and frozen-S1 tests pass. New multi-actor tests cover:
multiple active actors, simultaneous scanner contacts, multi-actor hearing,
nearest-overlap hit selection, independent damage/death, dead-contact removal,
cocoon activation/hatch spawn, cocoon destruction without spawn, distinct
scuttler lunge timing, all-hostile victory, and restart.

Packaged Windows tests and performance are recorded in `evidence/`.

## Feature inventory

| Capability | Classification |
|---|---|
| Adult alien art, movement, perception, attack, death | Already ported |
| Directional adult rendering, muzzle/hitscan, HUD, doors | Already ported |
| Single-contact tracker | Already ported; superseded by multi-contact |
| Scuttler art/animation/health/death | Restored in this milestone |
| Multi-actor Glon vocabulary and per-actor state | Restored in this milestone |
| Multi-contact proximity scanner | Restored in this milestone |
| Cocoon art/lifecycle/spawning/destruction | Restored in this milestone |
| Ambient background music streaming | Restored in this milestone; exact AVP file and gain corrected |
| Original AVP credits screen | Restored in this milestone (`C` overlay) |
| Scuttler player damage | Not in recovered AVP implementation; intentionally not invented |
| Scuttler-specific sound | No recovered asset; not invented |
| AVP three-cocoon layout | Adapted to two active plus two reserve actors |
| AVP SDL/OpenGL renderer | Intentionally omitted; raylib host retained |
| Additional AVP weapons, map rooms, lighting/texture work | Not ported / intentionally out of scope |

## Limits

Physical Windows acceptance is pending. Cocoon feet retain the accepted G6j.3
cosmetic limitation. Scuttler lunge is visual/timing only, as recovered.
Scuttler rendering uses extracted directional sprites on floor-anchored
billboards; no new artwork or animation was generated. No push, merge, tag,
release or deployment was performed.
