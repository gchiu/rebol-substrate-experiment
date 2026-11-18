# Glon/raylib host ABI (POC)

The interface is deliberately small. It adds no Glon syntax and no interpreter
changes.

## 1. Glon-owned state

`host-door.glon` maintains seven independent slots (IDs `0..6`):

| State | Type | Meaning |
|---|---|---|
| `host/open[i]` | int 0..64 | aperture; 0 closed, 64 fully open |
| `host/target[i]` | int 0/64 | target state |
| `host/timer[i]` | int ticks | close-delay countdown |
| `host/speed` | int | 4 units/tick |
| `host/delay` | int | 90 ticks = 1.5 s at 60 Hz |

Derived state is never stored twice:

- `target=0, open=0` — CLOSED
- `target=64, open<64` — OPENING
- `target=64, open=64` — OPEN
- `target=0, open>0` — CLOSING

The host never writes `open`, `target` or `timer` directly.

## 2. Host → Glon inputs

The host writes only these inputs, through pre-parsed blocks:

| Input | Type | Meaning |
|---|---|---|
| `host/near` | 0/1 | native distance query: player inside activation zone |
| `host/blocked` | 0/1 | native collision query: player occupies the door throat |
| `host/cur` | 0..6 | slot selected by the pre-parsed command block |

At startup the host prepares 28 blocks:

```glon
[ host/cur: i host/near: n host/blocked: b host/tick-one ]
```

for every `i` in `0..6` and every `n,b` in `{0,1}`. No source is parsed in the
frame loop. `host/tick-one` calls `host/update-one` for the selected slot.

If `near` is set, Glon raises `target` to 64 and refreshes the delay. If
`blocked` is set, it does the same so a closing leaf reverses. Otherwise the
delay counts down at full-open and target falls to 0. The aperture then moves
toward target at `host/speed`.

## 3. Glon → host outputs

A pre-parsed status block:

```glon
[ host/status ]
```

prints exactly 21 newline-separated integers:

```
open[0] target[0] timer[0] ... open[6] target[6] timer[6]
```

The host captures that stdout stream and parses it. This is the only state read
path; the host does not duplicate door logic.

## 4. Native host responsibilities

- `Vector2Distance` for the activation query.
- `CheckCollisionCircleRec` for door leaves, frames and treatment beds.
- Room/corridor containment and first-person movement.
- Camera, mouse/WASD input and raylib rendering.
- Door mesh position from `open[0]`: two panels retract symmetrically by
  `width * open / 128`.
- Native collision blocks a closed/partially open leaf; the same host path
  allows passage when the gap is wide enough.

## 5. Units, IDs, errors, ownership

- World units are metres in this POC.
- Door IDs are stable `0..6`; only ID 0 is the navigable room door. IDs `1..6`
  are independent Glon state slots for the seven-door benchmark.
- Door aperture is 0..64; speed is 4 aperture units per tick; delay is 90
  ticks.
- Activation radius is 2.8 m; player collision radius is 0.35 m.
- Glon run failures are fail-closed. A parse failure or HALT is reported and
  the host stops; no fallback C state machine runs.
- Managed loader growth is checked by the deterministic test. Repeated updates
  must not grow the loader.

## 6. Differences from archived AVP

- One shared Glon door component, seven slots, instead of the AVP ship-wide
  room/door table.
- Activation is a simple native radius; no directional room zones.
- No Alien, LOS, door audio, ship collision or room furniture state in Glon.
- No C door state machine; only input flags and output state.
- The archived AVP code remains untouched on `glon-avp-g6m-forward`.
