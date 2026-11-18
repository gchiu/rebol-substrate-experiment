# GCS-3 scene format

## Compatibility

- Legacy GCS-2 single-room files (`room width=... depth=... height=...`) are
  parsed by the original scene parser. They remain loadable and tested.
- A file with `room <id> ...` and/or `connect ...` is treated as a GCS-3
  multi-room scene. No silent reinterpretation of legacy files.

## Coordinates and units

- Metres; room `x,z` are world centres; `y` is up.
- Local coordinates in `place`/`prop`/`spawn` are relative to the room centre.
- Walls: `back` = -z, `front` = +z, `left` = -x, `right` = +x.
- Doors live in the derived corridor between two facing room walls; the door
  plane is at the corridor midpoint when a gap exists, or at the shared wall
  when rooms touch.

## Grammar

```text
scene <id>
room <id> x=<world> z=<world> width=<m> depth=<m> height=<m>
connect room=<A> wall=<back|front|left|right> to=<B> wall=<...> door=<id> width=<m>
spawn room=<id> x=<local> y=<m> z=<local> yaw=<deg>
component door|switch|light <id> host=<object|none> init=<0|1>
place switch|light <id> room=<id> x=<local> y=<m> z=<local> rotation=<deg> width=<m>
prop bed <id> room=<id> x=<local> y=<m> z=<local> rotation=<deg>
link switch <id> light <id>
```

## Validation and limits

- 1..4 rooms; fixed IDs 0..N-1; non-overlapping rectangles.
- Connections must use parallel facing walls, aligned perpendicular centres,
  positive/zero gap, unique room walls and unique door IDs. One corridor is
  derived per connection; corridors must not overlap room interiors or each
  other.
- Door components 0..N-1 must map one-to-one to connections.
- Spawn room/local position must be inside the room; graph must be reachable
  from spawn.
- Switch/light placements must be inside their room; host names must match;
  links must reference active IDs and at most one per light.
- Beds have fixed capacity 6 and room-local placement.
- Unknown records, duplicate IDs/rooms/places/links, invalid walls/IDs/positions,
  unsupported primitives, disconnected/orphan rooms, overlapping rooms/corridors
  and malformed files are rejected.
- No expressions, conditionals, includes or scripts.

## Save/reload

Multi-room save writes the same grammar; tests reload into a fresh session and
preserve room graph, IDs, connections, placements, initial state and links.

## Materials (GCS-4)

Scene files may include:

```text
material <id> type=brushed-metal|floor-plate|control-panel seed=<int> base=<r,g,b> ...
surface wall|floor|ceiling|door|bed|panel material=<id>
```

See `MATERIAL-FORMAT.md` for bounds. Materials are host-side rendering data;
they do not alter component state, collision or Glon behaviour. Scene save/reload
preserves material records and surface assignments.

## Texture graphs (GCS-5)

Graph texture records follow material/surface records in a scene:

```text
texture <id> size=<64..256>
node <id> op=<operation> ...
output node=<id>
material <id> type=graph texture=<graph-id> repeat=<0.05..16>
```

- Node IDs are exactly `0..N-1`; each reference (`input`, `a`, `b`) must name an
  earlier node. One `output` is required per graph.
- At most 4 graphs and 16 nodes/graph. Graph IDs are unique. Invalid IDs,
  missing outputs/inputs, forward refs, bad ranges, unsupported ops and
  malformed records are rejected.
- Graph definitions are host-side rendering data; they do not alter component
  IDs, state, links, collision or room graph.
- `material type=graph texture=<id>` must reference a defined graph. Fixed
  GCS-4 material types remain valid. `repeat` is metres per texture and is
  host-rendering-only.
- Save/reload preserves texture/node/output, graph material and surface records.
- Full operation semantics: `TEXTURE-GRAPH-OPS.md`.

Examples: `scene-texture-graph.gcs`, `scene-graph-cache.gcs`,
`scene-multiroom-graph.gcs`, `scene-graph-stages.gcs`,
`scene-graph-accept.gcs`.

## OpenKTG graphs (GCS-6)

An OpenKTG graph is declared by name and selected by an OpenKTG material:

```text
openktg <name> size=256
oktg_node <id> op=<operation> ...
oktg_output node=<id>
material <id> type=openktg graph=<name> [normal=<name>] repeat=<0.05..16>
```

- Names are unique, 1..63 chars of `A-Za-z0-9_-`.
- Up to 8 graphs and 32 nodes/graph; IDs must be ordered and references earlier.
- `oktg_output` is required once per graph.
- `normal=<name>` optionally names an auxiliary normal-map graph.
- OpenKTG records and materials are host rendering data; they do not alter
  component, collision or room-graph semantics.
- Existing `texture`/`node`/`output` GCS-5 records and GCS-4 material records are
  unchanged. A name may not be resolved across backends.
- Save/reload writes the same OpenKTG graph/material records.
- Full operations/bounds: `OPENKTG-OPS.md`.
