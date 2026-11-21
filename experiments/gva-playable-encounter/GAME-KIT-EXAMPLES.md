# Game Kit examples

These are complete, small Glon snippets in the current reference syntax. The
`gk/*` names are the proposed stable Game Kit vocabulary; the parentheses show
the current `gva/*` adapter names. No new parser forms are introduced.

## 1. Data-defined player resources

```glon
gva/player-health: 100
gva/max-health: 100
gva/ammo: 24
gva/ammo-cap: 48
gva/health-pack-amount: 25
gva/ammo-pickup-amount: 12
gva/med-station-amount: 30
gva/health-packs: 0
gva/ammo-packs: 0
gva/med-uses: 0
gva/item-taken: [ 0 0 0 ]
```

Equivalent vocabulary: `gk/health`, `gk/health-max`, `gk/item-amount`,
`gk/inv-count`, `gk/item-taken`.

## 2. Health pickup with cap and one-shot consumption

```glon
either = block-at gva/flags 12 1 [
    either = block-at gva/item-taken 0 0 [
        either < gva/player-health gva/max-health [
            gva/aset gva/item-taken 0 1
            gva/health-packs: + gva/health-packs 1
            gva/ih: + gva/player-health gva/health-pack-amount
            either > gva/ih gva/max-health
                [ gva/player-health: gva/max-health ]
                [ gva/player-health: gva/ih ]
        ] [ none ]
    ] [ none ]
] [ none ]
```

The host only selects the interaction and emits an item-use event. Glon owns
the amount, cap, consumption and inventory count.

## 3. Ammunition pickup

```glon
either = block-at gva/flags 13 1 [
    either = block-at gva/item-taken 1 0 [
        either < gva/ammo gva/ammo-cap [
            gva/aset gva/item-taken 1 1
            gva/ammo-packs: + gva/ammo-packs 1
            gva/ia: + gva/ammo gva/ammo-pickup-amount
            either > gva/ia gva/ammo-cap
                [ gva/ammo: gva/ammo-cap ]
                [ gva/ammo: gva/ia ]
        ] [ none ]
    ] [ none ]
] [ none ]
```

## 4. Reusable medical station

```glon
either = block-at gva/flags 14 1 [
    either < gva/player-health gva/max-health [
        gva/med-uses: + gva/med-uses 1
        gva/ih: + gva/player-health gva/med-station-amount
        either > gva/ih gva/max-health
            [ gva/player-health: gva/max-health ]
            [ gva/player-health: gva/ih ]
    ] [ none ]
] [ none ]
```

The station is intentionally repeatable, unlike health/ammo pickups. At full
health it is not offered by the host and Glon performs no state change.

## 5. Item records and restart

```glon
gva/aset gva/item-taken 0 0
gva/aset gva/item-taken 1 0
gva/aset gva/item-taken 2 0
gva/health-packs: 0
gva/ammo-packs: 0
gva/med-uses: 0
gva/player-health: 100
gva/ammo: 24
```

Reference restart also restores actors, cocoons, door, switch, ammo/health and
all item-taken flags. Host positions are restored by `gva_reset_scene_positions`.

## 6. Action mapping (native host, single table)

```c
[GK_ACT_PRIMARY_FIRE] = {KEY_SPACE, -1},
[GK_ACT_ALT_FIRE]     = {-1, MOUSE_BUTTON_LEFT},
[GK_ACT_FORWARD]      = {KEY_W, -1},
[GK_ACT_BACK]         = {KEY_S, -1},
[GK_ACT_LEFT]         = {KEY_A, -1},
[GK_ACT_RIGHT]        = {KEY_D, -1},
[GK_ACT_INTERACT]     = {KEY_E, -1},
[GK_ACT_RESTART]      = {KEY_R, -1},
[GK_ACT_CREDITS]      = {KEY_C, -1},
[GK_ACT_MUSIC]        = {KEY_M, -1},
[GK_ACT_DIAG]         = {KEY_F3, -1},
[GK_ACT_EXIT]         = {KEY_ESCAPE, -1}
```

Gameplay asks for actions through `gk_action_down/pressed`; key constants do not
appear in player/weapon code. F is retired. A future jump action can be added
without reusing Space.

## 7. Data-defined actor records

```glon
gva/a-type: [ 0 1 1 1 1 ]       ;; adult + scuttlers + reserves
gva/a-health: [ 100 50 50 0 0 ]
gva/a-state: [ 6 6 6 6 6 ]      ;; patrol/alert/attack/hit/dead
gva/a-aware: [ 0 0 0 0 0 ]
```

The host supplies positions/headings and animation; Glon supplies behaviour,
health, awareness and timing. Additional species currently require a host
sprite/collision descriptor.

## 8. Mission result

```glon
either < gva/player-health 1 [ gva/result: 2 ] [
    either = gva/all-dead 1 [
        either = gva/cocoons-resolved 1 [ gva/result: 1 ] [ none ]
    ] [ none ]
]
```

Victory is data/state-driven, not a hardcoded room check. Dormant cocoons count
as unresolved threats.

## 9. Item host descriptor (data shape)

```c
enum { GK_ITEM_HEALTH, GK_ITEM_AMMO, GK_ITEM_MED };
typedef struct { Vector3 pos; int kind; float radius; } GkItemSpec;
static GkItemSpec gk_items[] = {
    {{7.2f, 0.0f, -4.8f}, GK_ITEM_HEALTH, 1.8f},
    {{-4.0f, 0.0f, -10.0f}, GK_ITEM_AMMO, 1.8f},
    {{9.8f, 0.0f, -13.0f}, GK_ITEM_MED, 2.0f}
};
```

This is host placement/resource data; health/ammo values and consumption remain
in Glon.
