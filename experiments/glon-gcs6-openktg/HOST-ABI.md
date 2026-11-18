# GCS-3 host ABI

The structured GCS-1/GCS-2 ABI remains. GCS-3 adds host-only room-graph loading
and derived geometry; Glon component state is unchanged.

## Scene selection/loading

- `GCS_CONFIG=<path>` selects a scene at startup. No recompile.
- Legacy single-room files use the GCS-2 parser.
- Multi-room files use `scene`, `room`, `connect`, `spawn`, `component`,
  `place`, `prop bed`, `link`; host validates the graph and derives room walls,
  openings, corridors, door planes, collision and render placements.
- Host associations and room-local placements are data; no scene-specific C
  conditionals.

## Glon input

```c
r0_s1_g1a_live_event("in<door-id>-<mask>", NULL, 0, NULL);
r0_s1_g1a_live_event("use-s<switch-id>", NULL, 0, NULL);
```

Door mask: near/blocked. Events are edge-triggered and bounded by injected
counts. Invalid IDs are ignored.

## Tick/state

Pre-parsed tick blocks (`host/tick-1`/`host/tick`) and reset block. A `values`
block returns 25 integers (21 door + 2 switch + 2 light) via
`r0_s1_run_persistent`/`r0_s1_result`. Ordering: events → door update → switch
toggle → light link → state read.

## Ownership

- Glon: door/switch/light state, transitions, timing, obstruction, links.
- Host: room graph parsing/validation, geometry, wall openings/corridors,
  collision, camera, rendering, native spatial queries, host object handles.
- No C component state machines; no stdout state; no per-frame source parsing;
  no interpreter/frozen-S1 change.

## Errors

Malformed/invalid graphs fail before running. Invalid event IDs ignored.
Execution failures stop the host; no fallback.

## Materials (host-only)

The host parses `material`/`surface` records, generates 256×256 RGBA texture
images once at scene load, caches identical recipes, uploads textures after the
raylib context exists and releases them on scene cleanup. Materials never run
inside Glon and never alter collision, component state or links. See
`MATERIAL-FORMAT.md`.

## Texture graphs (host-only, GCS-5)

The host parses `texture`/`node`/`output` DAG records, validates topological
references and parameters, evaluates bounded 64..256² RGBA images on CPU,
caches identical graph definitions and uploads textures after the raylib
context exists. `material type=graph texture=<id> repeat=<m>` maps to surfaces;
repeat-aware UVs are rendering-only.

- Max 4 graphs/scene, 16 nodes/graph, 8 cached graph recipes.
- Node inputs may reference only earlier IDs; one output per graph.
- Graph generation never runs in Glon, never changes Glon state and never
  affects collision.
- Grader/test mode `--graph-dump` exports cached graph images and hashes after
  CPU evaluation; it does not create a window.
- No shader, external font/bitmap or per-frame graph evaluation.

## OpenKTG backend (host-only, GCS-6)

The host may select `type=openktg` and validates a named, ordered DAG before
calling the C-compatible adapter `oktg_adapter.h`. The adapter owns upstream
C++ `GenTexture` objects, computes liveness/budgets, evaluates nodes, converts
RGBA16 to RGBA8, and returns an image/hash. The host caches by backend identity,
pinned version and complete graph definition, uploads once after the raylib
context exists, and releases resources on unload.

- No OpenKTG headers or C++ objects are exposed to Glon; execution never occurs
  in the per-frame interpreter.
- Limits and accounting: 8 graphs, 32 nodes, 256², 8 MiB live, 2 MiB retained
  RGBA8. Unsupported operations/backends fail with diagnostics.
- OpenKTG normal maps are retained as data; the current fixed-function renderer
  uses baked OpenKTG Bump lighting. No shader is part of this ABI.
- GCS-4/GCS-5 material records and caches are untouched and separate.
