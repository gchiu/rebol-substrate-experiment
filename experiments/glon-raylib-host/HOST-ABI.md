# Glon/raylib host ABI (POC v2)

This document describes the actual interface implemented in
`glon_raylib_host.c` and `host-component.glon`. See `COMPONENT-ABI.md` for the
general component shape and future types.

## 1. Why this mechanism

The original POC used:
- 28 pre-parsed input blocks (one per door × near/blocked combination);
- stdout integer capture for application state.

That is replaced by:
- the existing **G1A live event boundary** for host-to-Glon input;
- the existing **`r0_s1_run_persistent` + `r0_s1_result`** APIs for
  Glon-to-host state, through a `values` block.

No new Glon syntax, interpreter change, frozen-S1 change or stdout state
protocol is used.

## 2. Input path

Host → Glon is one event per changed component input tuple:

```c
r0_s1_g1a_live_event("in<id>-<mask>", NULL, 0, NULL);
```

`mask` bits: bit 0 = `near`, bit 1 = `blocked`. The G1A live dispatcher binds
`current-event` and runs the application `do-event` block. `host/apply-event`
selects `in<id>-<mask>` from `host/event-table` and writes the input into the
component's slot. The native host computes `near` with raylib `Vector2Distance`
and `blocked` with native collision geometry.

Events are **edge-triggered**: if the tuple is unchanged, no source is parsed
and no event is dispatched. The G1A live boundary restores the loader
high-water mark after its event wrapper; the application state remains in
persistent managed storage. There is no per-frame source parsing.

## 3. Tick path

The host runs one pre-parsed tick block:

```c
r0_s1_run_persistent(door_count == 1 ? tick1 : tick7);
```

- `host/tick-1` updates component 0.
- `host/tick` updates components 0..6 in ascending ID order.

All received input events are applied before the tick. There is no parallel
execution and no host-owned door state machine.

## 4. State path

The host runs a pre-parsed `values` block and reads results:

```c
int n = r0_s1_run_persistent(status_block);
for (i...) int value = int_val(r0_s1_result(i, n));
```

One-door mode returns 3 values; seven-door mode returns 21 values, always
`open, target, timer` in ascending component ID order. No application state is
parsed from stdout.

## 5. Units, IDs, bounds

- World units are metres in this POC.
- Component IDs are `0..6`; ID 0 is the navigable door, IDs 1..6 are independent
  benchmark/visual instances.
- `open`/`target`: 0..64; `speed`: 4 units/tick; `delay`: 90 ticks (1.5 s).
- Activation radius: 2.8 m; player collision radius: 0.35 m.
- Capacity: 7 instances, fixed at load. No dynamic create/destroy.

## 6. Errors and ownership

- Invalid IDs/masks are ignored (no event-table row) and cannot mutate state.
- A dispatch/tick/status execution failure is reported and stops the host; there
  is no C fallback.
- Glon owns behavioural state and transitions.
- The host owns rendering, camera/input, native distance/collision and door
  mesh positioning.
- Loader stability and HALT behavior are checked over 1,000 updates.

## 7. Exact API surface used

- `r0_s1_init`
- `r0_s1_parse` / `r0_s1_run_persistent` (startup blocks only)
- `r0_s1_result`, `r0_s1_ran_cleanly`, `r0_s1_halt_reason`
- `r0_s1_g1a_live_event` (existing host event boundary)
- raylib `Vector2Distance`, `CheckCollisionCircleRec`, rendering/camera APIs

No interpreter file is modified by this experiment.
