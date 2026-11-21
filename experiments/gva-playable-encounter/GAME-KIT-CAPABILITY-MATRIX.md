# Game Kit capability matrix

Reference: GVA-2 `f134b45`, inspected implementation (not docs alone), GK-1
experimental worktree. "Reusable" means the capability can be reused without
changing GVA-specific constants; "GVA-specific" lists the hardcoding.

| Capability | Glon vocabulary | Host service / source | Tests | Status |
|---|---|---|---|---|
| World geometry/rooms/portals | host data; `gk/world-*` proposed | `world_prepare_arch`, GCS-11 arch, `glon_raylib_host.c` | arch/grid | Implemented, host-authoring specific |
| Static objects/materials | host data | GCS-11 object records/material cache | object/material | Implemented |
| Player locomotion | input actions + host `try_move` | `update_camera_input`, collision | movement/e2e | Implemented, host movement |
| Actor table/state | `gva/a-*` (`gk/actor-*`) | host positions/ray/render | multi | Implemented, fixed 5 slots |
| Adult/scuttler behaviours | `gva/actor-step` | host perception/render | multi | Implemented, 2 types |
| Perception/LOS | awareness/state | 3D LOS/range/bearing | gameplay | Implemented |
| Navigation/pursuit | state machine | room graph/waypoint | pursuit | Implemented, room graph |
| Inventory/resource counts | `gva/health-packs`, `gva/ammo-packs` | HUD/status | gva-test | Implemented, simple counts |
| Pickups/consumption | `gva/item-taken`, amounts | `gk_items`, interactions | gva-test | Implemented, fixed 3 items |
| Medical interaction | item2/med uses | interaction + HUD | gva-test | Implemented |
| Health/max/clamp | player/actor health | HUD | gameplay/gva-test | Implemented |
| Ammo/cap/cooldown | ammo/cap/cooldown | HUD/weapon | gva-test | Implemented, single weapon |
| Hitscan/damage/death | target/damage states | ray/AABB/LOS | gameplay/e2e | Implemented |
| Spawning | reserve actor slots | cocoon rendering/ray | multi | Partial: only cocoon reserve, no generic spawn API |
| Cocoon interactions | states/timers/link | render/AABB/flags | multi | Implemented, fixed 2 |
| Doors/switches | door/switch state | host door mesh/collision | e2e | Implemented, one door |
| Animation | state-driven | host sprite selection | direction test | Hardcoded adult/scuttler only |
| Audio/music | music-on | raylib sounds/music | music/click | Implemented, fixed asset table |
| HUD/scanner | status values | host draw + multi contacts | screenshot/e2e | Implemented, hardcoded layout |
| Objectives/result | objective/result | HUD | e2e | Implemented, GVA mission only |
| Restart | reset function | host scene reset | tests | Implemented |
| Save/load/checkpoint | none | GCS scene save only | — | Missing gameplay-state save |
| Mission triggers | none | none | — | Missing |
| Multiple weapons | none | none | — | Missing |
| Reload/ammo types | none | none | — | Missing |
| Projectiles/explosions | none | none | — | Missing |
| Armour/equipment | none | none | — | Missing |
| Keys/locks/terminals | none | none | — | Missing |
| Stairs/lifts/multi-deck | none | none | — | Missing |
| Generic actor spawn | reserve slots only | no dynamic descriptor API | — | Partial |
| Multiple HUD layouts | hardcoded | host draw | — | Missing |

## GVA-specific assumptions

- Seven-room GVA scene and cargo/actor positions.
- Five actor slots and two cocoons; adult/scuttler sprite/collision constants.
- One pulse rifle: 25 damage, 8-tick cooldown, 24 start, 48 cap.
- One door and its jamb controls.
- HUD/scanner placement and GVA objective text.
- Fixed item kinds/positions in `gk_items[]`; amounts in Glon.
- Fixed audio asset table.

## Implemented vs proposed

Implemented in GK-1: configurable action map, Space/LMB firing, WASD movement,
arrow-key turn/look with configurable rates and mouse-look suppression, health pack,
ammo pickup, medical station, simple inventory counts, item consumption and
restart restoration, HUD counts, F3 item diagnostics, generic interaction
routing, a low-poly reusable actor corpse, and readable scrolling credits.

Proposed only: the `gk/*` namespace as a stable cross-game API, declarative HUD,
trigger scheduler, save/load, multiple weapons, projectiles, armour, keys,
multi-deck navigation and data-driven actor/weapon/item descriptors.
