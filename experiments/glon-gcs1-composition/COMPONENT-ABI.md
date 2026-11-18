# GCS-1 component description and interface

## Scope

This milestone implements exactly three reusable types: **door**, **switch**
and **light**. It is deliberately not a general entity-component system.

## Fixed capacity

| Type | IDs | Host objects |
|---|---|---|
| door | 0..6 | `door.0`..`door.6` (door 0 navigable) |
| switch | 0..1 | `switch.0` visible; `switch.1` has `host=none` |
| light | 0..1 | `light.0` linked; `light.1` unlinked |

No dynamic allocation or arbitrary creation.

## Description format

Plain text `scene.gcs`, parsed by the host at setup:

```text
# type id host-object initial-state
component door 0 host=door.0 init=0
...
component switch 0 host=switch.0 init=0
component switch 1 host=none init=0
component light 0 host=light.0 init=0
component light 1 host=light.1 init=0
link switch 0 light 0
```

- `component` identifies type, stable per-type ID, host association and initial
  logical state (0/1).
- `link switch S light L` is the only connection form. A light has at most one
  switch link.
- Unknown lines, duplicate IDs, invalid IDs, bad host associations, duplicate
  light links, missing required components and malformed initial states are
  rejected.
- The host saves and reloads the same format through ordinary C file I/O; no
  Glon file primitive is added.

## Behaviour

- **Door:** reusable component IDs 0..6; native `near`/`blocked` input;
  independent open/target/timer, delay countdown and obstruction reversal.
- **Switch:** `use-s0`/`use-s1` toggles a pending pulse in Glon; the tick
  toggles the switch state. No C switch state.
- **Light:** linked light copies its switch state each tick; unlinked light 1
  stays at its configured initial value.
- Composition is data: `light-link[0]=switch 0`, `light-link[1]=-1`.

## Event ordering

1. host input events (door flags and switch use), ascending ID.
2. one tick: doors, then switch toggle, then light link application.
3. structured state read.

Multiple events before one tick are deterministic.

## Ownership/capacity/errors

- Glon owns all behavioural state and links.
- Host owns spatial interaction, rendering and handles.
- Fixed capacity as above; unknown IDs/masks ignored; execution failure stops.
- Loader stable: **43,252 cells** over 1,000 updates.
- No new language syntax, interpreter change or frozen-S1 change.

## Extension notes

Lights, switches and doors use different input/state shapes but share the same
event → tick → result mechanism. Future types (elevators, actors) can add
tables and a small status field range; they should not add per-instance C state
machines. A production construction set should replace the fixed tables and
G1A transition wrappers with a batched, typed command/state schema.
