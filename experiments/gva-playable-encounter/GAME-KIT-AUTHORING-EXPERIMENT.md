# Game Kit natural-language authoring experiment

## User prompt

> Create a small variation of the GVA encounter with two pickups: a health pack
> that restores 25 health but never exceeds 100, and an ammunition box that adds
> 12 pulse-rifle rounds with a 48-round cap. Add a medical station that heals 30
> health when interacted with, without exceeding 100. Show health-pack and
> ammo-pack counts on the HUD, prevent pickups being collected twice, and
> restore everything on restart. Use Space for primary fire and left mouse for
> alternative fire; retire F. Keep E, R, C, M, F3 and Esc.

## Generated Glon source

The agent added data and policy in `gameplay.glon`:

- `gva/max-health`, `gva/ammo-cap`, `gva/health-pack-amount`,
  `gva/ammo-pickup-amount`, `gva/med-station-amount`.
- `gva/item-taken` (three records), `gva/health-packs`, `gva/ammo-packs`,
  `gva/med-uses`.
- Item-use flags 12/13/14 and event rows `gva-item0-use` … `gva-item2-use`.
- Health/ammo/med item blocks in `gva/tick` with explicit cap checks.
- Restart reset for amounts, ownership and counts.

The full snippets are in `GAME-KIT-EXAMPLES.md` sections 1–5 and 8.

## New vocabulary required

`gk/item-kind`, `gk/item-amount`, `gk/item-taken`, `gk/inventory-count`,
`gk/health-max`, `gk/health-heal`, and the action map. The implementation keeps
the existing `gva/*` adapter names for compatibility.

## Native host changes

- `GK_ACT_*` enum, `gk_bindings[]`, `gk_action_down/pressed`.
- Generic `GkItemSpec gk_items[]` with three host placement/kind descriptors.
- Generic item interactions (`GVA_INTERACT_ITEM`) and item event dispatch.
- Item drawing with raylib primitives (no new asset).
- HUD pack counts and F3 item ownership/usage reporting.
- Tests for pickup proximity, consumption, caps, station reuse, mapping and
  restart.

## Failed attempts and corrections

1. The first item-test insertion matched an earlier `loader0` occurrence and
   landed in `scene_test`; it was moved into `gva_test`.
2. The full-ammo suppression test checked stale status after directly setting
   Glon ammo; a `gva_tick` refresh was added.
3. Rebuilding interactions from every status read made the 10,000-tick loader
   loop exceed the test timeout. Interaction rebuild was moved to the
   input/update/main frame path; the item logic remains in Glon.

## Test results

`--gva-test` passes item ownership, health cap, ammo cap, medical station reuse,
full-resource suppression, input mapping, and restart. `--gva-multi-test` and
`--gva-e2e` retain GVA behavior. Windows package tests are recorded under
`evidence/tests/`.

## Measurements

Measured on this reference branch: Linux 26.966 ms/37.1 FPS, tick
2,956,881 ns; Windows 19.190 ms/52.1 FPS (90-frame bench), tick 3,000,352 ns;
loader 52,420 (+576 over GVA-2); heap 35,168; Glon 561 lines/19,398 B; host
10,431 lines. The Windows package is 70,228,363 B/245 files, including the
bundled DejaVu Sans credit font. The corpse renders only in actor state 4 and
credits only when open; no measurable gameplay-tick regression was observed.

## Repeatability

The successful changes are limited to three composable layers: Glon data/policy,
a generic interaction record, and an action mapping. No new native subsystem was
created for the health pack, ammo box or station; all three use the same item
interaction path and the same status/HUD presentation.
