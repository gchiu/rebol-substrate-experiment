# G6N.3 — Expanded forward-section design (design only, not implemented)

Status: **design frozen for a future GPU-based host.** No G6N.3 geometry,
collision, rendering or host code has been applied to the current Glon build.
This document preserves the requested layout, dimensions and acceptance
requirements so they can be implemented against a library-backed host rather
than the bespoke Glon renderer/collision path.

## 1. Scale

The current forward section uses abstract world units. For the redesign:

- **1 world unit = 4 cm (0.04 m).**
- The full vessel is **about 75,000 units ≈ 3,000 m** long.
- The current G6M/G6N section (`x=128..2784`, about 2,656 units) is therefore
  about **106 m** — a forward subsection, not the whole ship.
- The proposed playable forward section is **about 12,800 units ≈ 512 m**,
  from the retained engineering/main-access area to the bow bridge. It is a
  coherent part of a 3 km vessel, not 3 km of empty corridor.
- At 8 units/tick and 60 ticks/s, movement is 480 units/s ≈ **19.2 m/s**.
  Movement speed is intentionally **not changed**; the larger spaces are
  traversed in tens of seconds, not hours.

These are design conversions. They do not alter the current Glon movement
constants or the current 64K memory map.

## 2. Retained aft section

Keep the accepted engineering compartment and main access relationship:

- Engineering room: `x=128..768`, `y=128..640` (retained).
- Engineering door: `x=768`, `y=256..384` (retained, automatic).
- Main access: `x=1280`, `y=256..384` (retained, automatic).
- Main access throat and the aft corridor remain connected to the new
  forward corridor.

## 3. Proposed forward layout

Coordinate convention remains `+X` toward the bow, `+Y` toward starboard.
The proposed corridor centre line is `y=320`; the main corridor is
`y=160..480` (**320 units / 12.8 m wide**), with a designated clear walking
lane of `y=272..368` (**96 units / 3.84 m**). The player/alien collision radii
remain unchanged.

| Space | Approx. bounds (units) | Approx. size | Door / connection |
|---|---|---|---|
| Main access | `x=1280`, `y=256..384` | 128-unit aperture | retained aft door, automatic |
| Forward corridor | `x=1280..11200`, `y=160..480` | 9,920 × 320 | central circulation, staggered entrances |
| COMMS | `x=2800..5200`, `y=-1200..160` | 2,400 × 1,360 | north door at `y=160`, `x=3400..3560` |
| CREW QUARTERS | `x=5600..8000`, `y=-1200..160` | 2,400 × 1,360 | north door at `y=160`, `x=6200..6360` |
| MED BAY | `x=3200..5600`, `y=480..2000` | 2,400 × 1,520 | south door at `y=480`, `x=3800..3960` |
| ENGINEERING CONTROL | `x=6000..8400`, `y=480..2000` | 2,400 × 1,520 | south door at `y=480`, `x=6800..6960` |
| BRIDGE | `x=11200..12800`, `y=-880..1520` | 1,600 × 2,400 | bow door at `x=11200`, `y=224..416` |

Entrances are deliberately staggered: the north-side COMMS/CREW doors and the
south-side MED/ENGINEERING CONTROL doors are separated along `x` and never
face one another. The bridge is a full-width command space at the bow.

These coordinates are a design target, not applied code. They may be adjusted
when the GPU host's collision/nav representation is selected, provided the
functional requirements below are preserved.

## 3a. Top-down schematic (design anchors)

```
                         BOW
                    +-----------+
                    |  BRIDGE   |
                    |  x11200+  |
                    +-----+-----+
                          |
  north  +---------+      |      +---------+
  y<160  | COMMS   |      |      | CREW    |
         | x2800   |      |      | x5600   |
         +----+----+      |      +----+----+
              |           |           |
  ============+===========+===========+============  main corridor y160..480
              |           |           |
  south  +----+----+      |      +----+----+
  y>480  | MED BAY |      |      | ENG CTRL|
         | x3200   |      |      | x6000   |
         +---------+      |      +---------+
                          |
                    +-----+-----+
                    | MAIN      |
                    | ACCESS    |
                    | x1280     |
                    +-----------+
                         AFT
```

Door positions are staggered: COMMS north at `x≈3400`, CREW north at
`x≈6200`, MED south at `x≈3800`, ENGINEERING CONTROL south at `x≈6800`.
No two room doors face each other across the corridor.

## 4. Room requirements

### BRIDGE

- Substantial command area with a central command position and clear walking
  space around it.
- Multiple consoles/stations around the perimeter and a central navigation
  island.
- Clear sightline from the command position to the forward viewports.
- Circulation aisle at least 96 units (3.84 m) around consoles.

### COMMS

- Multiple communications workstations, equipment racks and operator
  positions.
- Racks along the walls; operator chairs pulled clear of the circulation aisle.
- Separate transmit/receive and equipment zones where practical.

### CREW QUARTERS

- Multiple sleeping berths and storage alcoves.
- Distinct sleeping, storage and small communal zones.
- Berths and lockers against walls, leaving a continuous aisle.

### MED BAY

- Multiple treatment positions and diagnostic/medical equipment areas.
- Beds and equipment arranged so a patient stretcher route remains clear.
- Separate treatment, diagnostic and supply zones where practical.

### ENGINEERING CONTROL

- Larger control room with monitoring stations and machinery interfaces.
- Multiple operator positions and a clear walk route around the control island.
- Direct relationship to the retained engineering compartment.

All rooms must be genuinely explorable: larger navigable collision geometry,
not enlarged wall outlines around the old furniture layout.

## 5. Corridor and clearance rules

- Keep a continuous clear central walking lane of at least 96 units
  (3.84 m). No barrel, crate, corpse or equipment may intrude into it.
- Barrels and clutter go into **storage alcoves, wall-side equipment bays or
  dedicated cargo areas**, never directly opposite one another across the
  walking lane.
- No opposing obstacle pair may reduce the passage below the clear-lane
  requirement when their collision footprints are measured, not just their
  sprites.
- Dead Alien bodies remain visually present but must not block routine
  movement; corpse collision is passable or confined outside the lane.
- Add structural bulkheads at meaningful intervals, with doorway/throat
  widths that preserve the lane.
- Directional signage at every entrance; lighting changes mark room
  identities and major bulkheads.
- The player must be able to walk the entire corridor without weaving around
  obstacles, with doors open, closed and partially open.

## 6. Door requirements

Retain all seven automatic doors and all G6N.1 corrections:

- Independent per-door state.
- Directional activation zones recalculated for the new room positions.
- Opening and closing hiss, separate audio events.
- Reversal and obstruction protection.
- Main Alien activation.
- Correct signage orientation on both faces.
- Exact collision and LOS consistency for closed, partially open and fully
  open leaves.
- No manual E operation unless separately requested.

Doors must not be placed directly opposite one another without a documented
functional reason. The proposed layout separates them by at least 2,000 units
along the corridor.

## 7. Canonical layout data

The future host should own one canonical layout table containing:

- room identifiers and bounds;
- door position, axis, span, activation side/depth and signage;
- corridor connections;
- furniture and obstacle placement;
- collision/LOS bounds and broadphase bounds;
- lighting/signage zones.

Door configuration, collision walls, LOS walls, furniture collision and
signage should be derived from that table. Do not scatter duplicate
coordinates through C and Glon. The existing Glon game state and host ABI
should be preserved while geometry becomes host/library data.

## 8. Performance requirements for the future host

The current G6N.2 global union broadphase is insufficient for the expanded
corridor. The future host must implement, at minimum:

- conservative per-door AABB rejection for collision queries;
- conservative per-door AABB rejection for LOS segment queries;
- exact leaf narrowphase retained for accepted doors;
- no managed-cell allocation or bounds rebuilding in the query loop;
- counters for broadphase rejects, narrowphase calls and query counts;
- benchmarks with broadphase on/off on identical deterministic workloads;
- average and 95th-percentile frame times, simulation/render split, movement
  distance, query counts and managed heap usage;
- separate long-corridor and room benchmark scenes.

Do not claim performance recovery unless measurements show it. The G6M
reference baseline remains approximately **59.14 ms/frame / 16.9 FPS** on the
current Linux GL bench; the G6N.2 union broadphase was **90.73 ms / 11.0 FPS**
versus **104.92 ms / 9.5 FPS** disabled.

## 9. Validation plan (not yet implemented)

- Extended-corridor traversal with a clear-lane clearance assertion using
  real collision geometry.
- Entry/exit through every door, from both sides.
- Room-to-door connectivity.
- No collision-wall gaps and no unintended teleportation.
- Player and Alien navigation through every room.
- Door activation from both sides and independent state.
- LOS through closed, partially open and fully open doors.
- Broadphase/narrowphase equivalence on representative and boundary cases.
- Repeatable open/close/reversal/obstruction cycles.
- Corridor traversal with doors open, closed and partially open.
- Automated failure if an obstacle intersects the designated walking lane.
