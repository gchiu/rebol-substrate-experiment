# GCS-1 host ABI

GCS-1 keeps the existing structured ABI and adds component kinds without new
language or runtime syntax.

## Input

Existing G1A live events:

```c
r0_s1_g1a_live_event("in<door-id>-<mask>", NULL, 0, NULL);
r0_s1_g1a_live_event("use-s<switch-id>", NULL, 0, NULL);
```

- Door mask: bit 0 `near`; bit 1 `blocked`.
- Switch event: a single edge-triggered use event.
- Events are dispatched only on input changes, in ascending component ID order.
- No per-frame source parsing. The existing G1A wrapper restores the loader
  high-water mark after each event.

## Tick

Pre-parsed blocks:

- `[ host/tick-1 ]` — door 0 plus switches/lights.
- `[ host/tick ]` — doors 0..6 plus switches/lights.

Order inside a tick: door update (ID order) → switch toggle → light link
application. All input events are applied before the tick.

## State

A pre-parsed `values` block returns 25 integers:

```text
door 0..6: open, target, timer      (21)
switch 0..1                          (2)
light 0..1                           (2)
```

The host reads them with `r0_s1_run_persistent` and `r0_s1_result`. No stdout
parsing is used.

## Ownership

- Glon: door state/timing/obstruction, switch state, light state, switch→light
  link.
- Host: input, native switch/door distance queries, collision, camera,
  rendering and object handles.
- No C switch/light/door state machine.
- Invalid IDs/masks do not match a table and are ignored; execution failures
  stop the host. There is no fallback.

## Limits

Fixed capacity: 7 doors, 2 switches, 2 lights. No dynamic create/destroy.
Host object associations are validated from `scene.gcs`.
