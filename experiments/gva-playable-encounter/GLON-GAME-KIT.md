# Glon Game Kit — GK-0 architecture and vocabulary

Status: experimental, implemented on `glon-game-kit-gk0` from GVA-2 `f134b45`.
The playable GVA-2 baseline remains separate and untouched.

This is a small composable vocabulary for AI-authored games. It is deliberately
not a general-purpose engine and does not add parser, evaluator, GC or memory-map
features. The reference implementation is the GVA-2 encounter with generic
items, health/ammo pickups, inventory counts, an interaction station, a
configurable action map with keyboard turning, and readable scrolling credits.

## Ownership boundary

**Glon owns:** gameplay state and policy — player/actor health, awareness,
movement/attack state, targets, damage outcomes, item amounts/consumption,
inventory/resource counts, objective/result, restart reset, music on/off and
mission progression. Numbers and thresholds live in `gameplay.glon`.

**Native host owns:** spatial and presentation services — world/room/object
geometry, collision, ray/sphere queries, LOS, navigation path queries, actor
positions/headings, input devices and action bindings, frame-time camera turn/
look rates, rendering, animation selection, audio decoding/mixing, HUD and
credits drawing, and Windows packaging. The host
does not decide item healing, inventory ownership, weapon damage or victory.

**Data boundary:** actor/item/weapon *kinds* and amounts are data. Positions,
meshes, sprite atlases and room graphs are host resources. A missing native
service is documented as a contract; Glon does not fake it.

## Vocabulary

Names below are the stable Game Kit vocabulary. The current GK-1 implementation
uses the `gva/` namespace as its reference adapter and is listed in parentheses.

### WORLD
- `gk/world-room` — room identity/topology supplied by the host.
- `gk/world-connection` — portal/door graph edge.
- `gk/world-prop` — static geometry placement.
- `gk/world-spawn` — player/actor spawn point.
- `gk/world-state` — door/lift/terminal state where Glon owns it.
- Reference: GCS-11 `world`/`arch`, host `world_prepare_arch`; GVA has seven
  rooms, six connections and 84 objects. World construction is host-authored
  data, not a Glon vocabulary yet.

### ACTOR
- `gk/actor-count`, `gk/actor-type`, `gk/actor-active`, `gk/actor-alive`.
- `gk/actor-health`, `gk/actor-state`, `gk/actor-aware`, `gk/actor-hit-timer`,
  `gk/actor-attack-timer`.
- `gk/actor-last-known` is host-held position; Glon holds whether it exists and
  the behavioural state.
- Reference: `gva/a-*`; five actor slots, shared `gva/actor-step`. Types are
  data (`0` adult, `1` scuttler); reserve slots can be activated by cocoons.

### PLAYER
- `gk/player-health`, `gk/player-max-health`.
- `gk/player-ammo`, `gk/player-ammo-cap`.
- `gk/player-active-weapon`.
- `gk/player-action` is host input; Glon sees fire/use/intent events.
- Reference: `gva/player-health`, `gva/ammo`, `gva/has-weapon`.

### ITEM
- `gk/item-kind` — data-defined kind.
- `gk/item-amount` — health/ammo/other amount.
- `gk/item-taken` — consumed flag; prevents repeat collection.
- `gk/item-use` — interaction request/event.
- Reference: three GK-1 items (`gva/item-taken`, host `gk_items`), with amounts
  `gva/health-pack-amount`, `gva/ammo-pickup-amount`,
  `gva/med-station-amount`.

### INVENTORY
- `gk/inv-count` — simple resource count.
- `gk/inv-capacity` — not implemented in GK-1.
- Reference: `gva/health-packs`, `gva/ammo-packs`, `gva/med-uses`.

### HEALTH
- `gk/health`, `gk/health-max`, `gk/health-damage`, `gk/health-heal`.
- Healing clamps to max; damage clamps at zero.
- Reference: player health + actor health, with explicit max/cap values.

### WEAPON
- `gk/weapon-kind`, `gk/weapon-damage`, `gk/weapon-cooldown`,
  `gk/weapon-ammo-cost`, `gk/weapon-fire`.
- Reference: one hardcoded pulse rifle: 25 damage, 8-tick cooldown, 24 start
  rounds, 48 new cap. Multiple weapons are not yet ported.

### COMBAT
- `gk/combat-target`, `gk/combat-hit`, `gk/combat-damage`, `gk/combat-death`.
- Host supplies actor/cocoon AABB hit selection and LOS; Glon applies damage.
- Reference: `gva_shot_target`, actor/cocoon damage events and actor death state.

### INTERACTION
- `gk/interaction-nearest`, `gk/interaction-kind`, `gk/interaction-use`.
- Reference: host builds weapon, door, item and station interactions; E is
  `GK_ACT_INTERACT`. Glon receives item/door/pickup events.

### TRIGGER
- `gk/trigger-when`, `gk/trigger-action`, `gk/trigger-once`.
- Not implemented. The cocoon activation is the only proximity/lifecycle trigger;
  it is not a general mission trigger scheduler.

### NAVIGATION
- `gk/nav-room`, `gk/nav-path`, `gk/nav-waypoint`, `gk/nav-blocked`.
- Host exposes room graph/LOS/path queries; Glon owns pursuit/investigate states.
- Reference: `gva_next_waypoint_for`, actor states `1`/`6`, scuttler pursuit.

### MISSION
- `gk/mission-objective`, `gk/mission-result`, `gk/mission-complete`.
- Reference: `gva/objective` (0 acquire, 1 search, 2 eliminate) and
  `gva/result` (0 live, 1 victory, 2 death). Victory requires all actors and
  resolved cocoon threats.

### AUDIO
- `gk/audio-music-on`, `gk/audio-event`.
- Host owns asset loading/streaming/mixing; Glon owns music policy. SFX event
  names currently map to host sounds (`rifle`, `impact`, `thud`, `shriek`,
  door). No general audio-definition table yet.

### HUD
- `gk/hud-health`, `gk/hud-ammo`, `gk/hud-inventory`,
  `gk/hud-objective`, `gk/hud-scanner`.
- Host renders; Glon supplies values. No declarative HUD layout vocabulary yet.

### GAME-STATE
- `gk/game-result`, `gk/game-restart`, `gk/checkpoint`.
- Reference: `gva/result`, restart reset. Gameplay save/load is not implemented;
  GCS scene save/reload is a separate host facility.

## Controls

`gk_bindings[]` is the single action-to-input table. Gameplay code calls
`gk_action_down/pressed`, not key constants.

| Action | Input |
|---|---|
| Primary fire | SPACE |
| Alternative fire | Left mouse |
| Move | WASD |
| Aim/look | Mouse |
| Interact | E |
| Restart | R |
| Credits | C |
| Music | M |
| Diagnostics | F3 |
| Exit | Esc |

`F` is retired. Primary/alternative both request the current weapon fire.
Jumping is intentionally unbound; adding it later must use a new action/binding
so Space remains primary fire by default.

## GK-1 demonstration

- Health pack: restores 25, capped at 100; consumed once; increments health-pack
  count.
- Ammunition pickup: adds 12 pulse-rifle rounds, capped at 48; consumed once;
  increments ammo-pack count.
- Medical station: repeated interaction heals 30 up to max; only usable below
  max; counts interactions.
- HUD shows health-pack/ammo-pack counts; F3 shows item ownership and usage.
- Restart restores health, ammo, item-taken flags and counts.
- Pickups use existing interaction and HUD mechanisms; simple raylib primitives
  are used because no suitable existing pickup asset exists. No new artwork was
  introduced.

## Expansion contracts

- **Multiple weapons/switching:** Glon needs a weapon-definition table and active
  index; host needs per-weapon view models, cooldown/FX and ammo mapping. Current
  single-weapon fields are insufficient.
- **Reload and ammo types:** Glon needs magazine/reserve and ammo-type ownership;
  host needs reload animation and per-type pickup mapping.
- **Projectiles/explosions:** host needs projectile lifecycle, continuous
  collision, area queries and damage falloff; Glon needs per-projectile state or
  host-owned transient effects with Glon damage results.
- **Armour/consumables:** inventory vocabulary/equipment slots and damage
  absorption rules; host HUD only.
- **More species:** actor type data already allows additional type IDs, but host
  needs data-driven sprite/animation/collision descriptors. The current host
  hardcodes adult/scuttler assets and volumes.
- **Stairs/lifts/multi-deck:** host needs nav layers/vertical movement and
  collision; Glon needs deck-aware room graph and transit states.
- **Keys/locks/terminals:** Glon needs inventory keys and lock predicates; host
  needs interaction targets and visual states.
- **Mission triggers/sequences:** a Glon trigger/event scheduler is missing.
- **Save/load/checkpoints:** a gameplay-state serializer is missing. Existing GCS
  scene save is geometry/config, not actor/inventory/mission state.

## Constraints

No frozen-S1 changes, parser/evaluator/GC refactoring or managed memory-map
enlargement. World geometry/rendering remain host-owned. The GVA-2 baseline is
not modified by this worktree.
