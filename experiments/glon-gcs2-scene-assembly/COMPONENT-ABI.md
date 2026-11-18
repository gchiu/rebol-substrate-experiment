# GCS-2 component and scene ABI

## Components

Same reusable Glon component source `host-components.glon` supports:

- door IDs 0..N-1 (N≤7); all share door behaviour.
- switch IDs 0..M-1 (M≤2); use event toggles logical state.
- light IDs 0..K-1 (K≤2); linked light copies switch state each tick.

Scene-specific counts are injected; no duplicated Glon source per instance.
Only door 0 is rendered/collidable; logical doors 1..6 in the medical scene
remain independent activation slots.

## Placements and host associations

`scene.gcs` supplies `place` records for room position/orientation/width and
`host=` object associations. `host=none` means a logical component with no
rendered object. Host validates associations, then derives room walls, door
opening, corridor, switch/light meshes and bed props.

## Connections

`link switch S light L` is data. Each light has at most one switch. Glon applies
the links during tick. There is no `if scene == ...` or C connection logic.

## Scene capacity

Fixed: 7 doors, 2 switches, 2 lights, 6 beds. No dynamic allocation or arbitrary
creation. Active IDs must be contiguous from zero. All scene state is in static
host storage (`SceneConfig`, 1348 bytes) plus fixed Glon arrays.

## Determinism and ownership

- Host events (ID order) → Glon tick (doors, switches, lights) → state read.
- Glon owns behaviour; host owns geometry/spatial/render.
- Invalid IDs/links/positions are rejected at load; unknown event IDs ignored.
- Loader stable at **43,316** cells over 1,000 updates; no HALT.

## Unsupported / deferred

- General entity component system, dynamic create/destroy, arbitrary
  expressions/scripts, doors on other walls, elevators/actors, audio and Windows
  build.
