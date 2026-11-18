# Glon component ABI (POC v2)

This is the structured replacement for the POC's stdout integer capture and its
28 pre-parsed per-door input blocks. It is implemented through existing public
runtime facilities: the G1A live event boundary for input and
`r0_s1_run_persistent` + `r0_s1_result` for state reads. No interpreter, parser,
frozen S1 or language syntax was changed.

## Goals

- One reusable behavioural definition per component type.
- Multiple independent instances with stable IDs.
- Explicit ownership: Glon owns behaviour; the host owns geometry, rendering,
  camera, native distance and collision.
- Bounded memory and deterministic ordering.
- No per-frame source parsing and no application-state stdout protocol.

## Current implementation

Implemented type: **automatic door**. Instances: **IDs 0..6**.
The source is `host-component.glon`; the native host is
`glon_raylib_host.c`.

### Identity and capacity

- IDs are stable integers `0..N-1`; current `N=7`.
- The event table is the instance registry.
- There is no dynamic creation/destruction in this POC. Capacity is fixed at
  seven. Tokens outside the table are ignored.
- IDs identify component state; the host owns the matching geometry/instance
  handles.

### Input events

Host → Glon uses the existing G1A live event boundary:

```c
r0_s1_g1a_live_event("in<id>-<mask>", NULL, 0, NULL);
```

The token is a stable word; `mask` is the native input bitfield:

| bit | Door input |
|---|---|
| 0 | `near` (native distance query) |
| 1 | `blocked` (native collision query) |

For example `in3-1` means component 3 is near, not blocked. The event handler
selects `in<id>-<mask>` from `host/event-table`, then writes the input bits into
the component's `host/near[id]` and `host/blocked[id]` slots. Glon does not
receive a C-side state transition.

Input events are **edge-triggered**: the host dispatches only when its input
tuple changes. A wrapper is parsed by the existing G1A live boundary for that
transition; the loader high-water mark is restored after the dispatch. This is
not per-frame parsing and does not grow the loader.

### Tick

Host → Glon:

```c
r0_s1_run_persistent(tick_block); /* [ host/tick ] or [ host/tick-1 ] */
```

`host/update-one` is the reusable behaviour. `host/tick` updates IDs 0..6 in
ascending order; `host/tick-1` updates only ID 0 for the one-door workload.
Events are applied before the tick, so ordering is deterministic:
**input events (ID order) → tick (ID order) → state read**.

### Output state

Host reads structured values with the existing public result API:

```c
int n = r0_s1_run_persistent(status_block);
cell v = r0_s1_result(i, n);
```

The status block is:

```glon
[ values [ block-at host/open 0 block-at host/target 0 ... ] ]
```

For the full seven-door mode it yields 21 integers in ID order:
`open, target, timer` × IDs 0..6. One-door mode yields 3 integers. The host
uses `r0_s1_result`, not stdout. No application state is parsed from text.

### State ownership

Glon owns `open`, `target`, `timer`, speed, delay and all transitions:
open/close, delay countdown, obstruction reversal and independent instance
state. The host only supplies `near`/`blocked` and consumes state to position
the door mesh and resolve collision.

### Door semantics

- `open` 0..64; `target` 0/64; `timer` ticks.
- Speed 4 units/tick; delay 90 ticks (1.5 s at 60 Hz).
- `near` or `blocked` raises target to 64 and refreshes the delay.
- At full open and clear, the delay counts down; then target becomes 0.
- Aperture moves toward target by speed; target is clamped.
- Closed: target0/open0. Opening: target64/open<64. Open: 64/64.
  Closing: target0/open>0.

### Errors, bounds and failure

- Unknown IDs/masks do not match the event table; they are ignored and do not
  mutate state. Tests cover `in7-0` (capacity) and `in0-4` (invalid mask).
- An event dispatch failure is reported and stops the host. There is no C
  fallback state machine.
- Tick/status failure (HALT, context full, stack sentry) is reported and stops
  the host.
- Loader capacity is checked by the test over 1,000 updates. Current stable
  loader high-water mark: **42,708 cells**.

## Generalisation for future component types

The same shape can cover lights, switches, elevators and actors without an
entity-component framework:

- **Input event:** `in<id>-<mask>`, where the type defines mask bits.
- **Tick:** one pre-parsed type tick block, instances in ascending ID order.
- **State read:** one pre-parsed `values` block, fields in a documented order.
- **Identity/capacity:** the type table supplies stable IDs and bounds.
- **Errors:** unknown IDs/masks ignored; execution failure stops; no fallback.

Examples (proposed, not implemented):

| Type | Input bits | State cells |
|---|---|---|
| Door | near, blocked | open, target, timer |
| Light | power, motion | level, target, timer |
| Switch | pressed, latched | state, pulse |
| Elevator | call-up, call-down, occupied | floor, target, door, timer |
| Actor | move mask, action | pose, health, state, timer |

The current POC implements only the door type. A production host should expose
a batched input API and a typed state schema, but the ownership/ordering rules
above are intended to remain.

## Differences from the archived POC

| Area | POC 75ffd6f | Component ABI |
|---|---|---|
| Input | 28 pre-parsed input blocks | edge-triggered G1A live events |
| State read | stdout integer capture | `values` + `r0_s1_result` |
| Source per door | one block per combination | one shared event table + one tick |
| Loader | 42,435 | 42,708 |
| One-door tick | 0.193 ms (POC med.) | 0.235 ms |
| Seven-door tick | 1.127 ms (POC med.) | 1.310 ms |
| Communication | pre-parsed block switching | event transition + structured results |

The ABI is more explicit and general, but is **not measurably faster**; see
`evidence/abi-comparison.txt`. It is slightly slower in Glon update time and
uses 273 more loader cells.
