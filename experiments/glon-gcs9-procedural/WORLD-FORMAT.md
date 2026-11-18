# GCS-9 Phase A world descriptor

`world.glon` is loadable Glon source. It contains the construction recipe and
the descriptor writer; the descriptor itself is ordinary managed data.

## Units and ownership

- All integer coordinates and dimensions are millimetres.
- Glon owns room count, layout, dimensions, adjacency, deterministic variation,
  material palette choice, component placement records and spawn.
- A host owns validation, conversion into native structures, geometry,
  collision, rendering and persistence.
- The grid is one recipe. The record schema is not grid-specific: records are
  flat, fixed-size and counted by the header.

## Layout

```text
header: magic version units nrooms nconn ncomp spawn_room spawn_x
        spawn_y spawn_z spawn_yaw                          (11 cells)

room:   id x z width depth height palette                  (7 cells)

conn:   id room_a room_b wall_a wall_b width kind          (7 cells)

comp:   id type room x y z rotation width init             (9 cells)
```

Header fields:

| Field | Value |
|---|---|
| `magic` | `4609` (`0x1201`) |
| `version` | `1` |
| `units` | `1000` (millimetres) |
| `nrooms` | room-record count |
| `nconn` | connection-record count |
| `ncomp` | component-record count |
| `spawn_room` | room ID containing the spawn |
| `spawn_x/y/z` | room-local spawn position |
| `spawn_yaw` | degrees |

Room records use world-centre `x,z`; `palette` is a future material-palette
selector, not an embedded texture graph. Connection `kind` is `0` for an open
portal and `1` for a future door. Walls use the GCS-3 IDs: `0=back`, `1=front`,
`2=left`, `3=right`. Component `type` is `1=switch`, `2=light` in Phase A; the
record contains room-local placement.

## Phase A grid recipe

```text
world/build-grid rows cols seed
```

- Emits `rows * cols` rooms and `2*rows*cols - rows - cols` connections.
- A 10×10 grid therefore emits 100 rooms and 180 open-portal connections.
- Room IDs and connection IDs are sequential; component IDs equal room IDs.
- Room dimensions and palette come from the bounded application-level LCG in
  `world.glon`; the same seed reproduces the same descriptor.
- The grid uses open portals. Components are placement records only; no
  component state machine is loaded or scaled in Phase A.

## Reclamation

`world/build-grid` returns the descriptor on the data stack and clears its
internal global reference before returning. The verifier copies/hashes the
records, then runs `world/collect`; the ordinary collector reclaims the
construction-time block. This preserves Glon authority because the descriptor
is generated and owned by Glon, and the host is only a consumer.
