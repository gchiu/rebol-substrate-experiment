# GCS-2 host ABI

The structured GCS-1 ABI is preserved. GCS-2 adds scene data/count validation,
not new runtime primitives.

## Scene input

- `GCS_CONFIG=<path>` selects a scene at startup. No recompilation or live
  switching is required.
- Host reads `scene.gcs`, validates it, derives room/object geometry, collision
  and render placements, then injects only counts/initial state/links into
  Glon.
- Host object associations come from the scene file; Glon never owns geometry.

## Glon input

Existing G1A live events:

```c
r0_s1_g1a_live_event("in<door-id>-<mask>", NULL, 0, NULL);
r0_s1_g1a_live_event("use-s<switch-id>", NULL, 0, NULL);
```

Door mask: bit 0 `near`, bit 1 `blocked`. Events are edge-triggered, in
ascending ID order. The injected `host/door-count`, `host/switch-count` and
`host/light-count` bound which IDs are accepted; out-of-scene IDs are ignored.

## Tick and state

Pre-parsed blocks:

- `[ host/tick-1 ]` for one active door plus switches/lights.
- `[ host/tick ]` for seven active doors plus switches/lights.
- `[ host/reset ]`.
- `values` block read through `r0_s1_run_persistent`/`r0_s1_result`:
  21 door values + 2 switch + 2 light = 25 integers.

Ordering: input events → door updates → switch toggles → light links → state
read.

## Ownership

- Glon: door/switch/light state, transitions, timing, obstruction and links.
- Host: scene parsing/validation, room/object geometry, native distance,
  collision, camera, rendering and object handles.
- No C component state machine, no stdout application state, no per-frame source
  parsing, no interpreter/frozen-S1 change.

## Errors

Malformed/out-of-range/duplicate scene records fail safely before a scene runs.
Invalid IDs/masks are ignored. Event/tick/status execution failure stops the
host; there is no fallback.
