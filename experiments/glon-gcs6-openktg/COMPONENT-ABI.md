# GCS-3 component and room-graph ABI

## Components

Same `host-components.glon` source supports doors (IDs 0..6), switches (0..1)
and lights (0..1). Door IDs in a multi-room scene map one-to-one to connection
records. Switches/lights are placed in room-local coordinates and linked by data.

## Room graph

- Up to 4 rectangular rooms, world-centre `x,z` and dimensions.
- Connections use parallel facing walls; doors are derived at corridor midpoint.
- Corridors are derived rectangles between openings; no CSG/polygons/navmesh.
- One opening per room wall; graph must be reachable from spawn.
- Room/corridor collision is the union of walkable rectangles plus door leaf
  collision.
- Host derives walls with openings, floor/ceiling, corridor side walls and door
  mesh placement. Glon is not aware of geometry.

## State/order

- Host events (near/blocked/use) ascending ID → Glon door update → switch toggle
  → light link → structured state read.
- Glon owns behaviour; host owns geometry/spatial/render.
- No scene-conditional C behaviour.

## Capacity/errors

- 4 rooms, 6 connections, 7 doors, 2 switches, 2 lights, 6 beds.
- Invalid IDs/walls/links/rooms/positions, duplicate definitions, overlapping
  rooms/corridors, disconnected rooms and malformed files are rejected.
- Loader stable at **43,316** cells over 1,000 updates; no HALT.

## Deferred

General room/portal graph, dynamic registration, other wall orientations for
doors beyond facing-parallel connections, elevators/actors, audio, production
collision/navigation and Windows host.

## Materials (GCS-4)

Material recipes/assignments are scene-level host data and do not change the
component ABI. Doors/switches/lights keep the same IDs, events, state and links;
material appearance is resolved by the host renderer.

## Texture graphs (GCS-5)

Graph textures are host rendering data. They do not change the component ABI:
door/switch/light IDs, events, state ordering, links, collision, loader size and
Glon source remain unchanged. Scene graph records and `material type=graph` are
parsed and applied by the host only.

## OpenKTG backend (GCS-6)

OpenKTG is host-only material rendering. Component IDs, events, timing, links,
collision, loader size and Glon source are unchanged. A scene may use GCS-4,
GCS-5 and OpenKTG materials without changing the component ABI; backend choice
is resolved entirely in the native host.
