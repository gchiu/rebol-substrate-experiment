# GCS-11 object catalogue — Phase B and industrial details

The host owns reusable procedural definitions; Glon owns composition and
placement. Definitions are shared by every instance. Material roles map onto
the approved GCS-11 surface set or small flat colours; no new texture graph is
generated for objects.

## Record format

```text
[ type room x y z rotation scale material flags ]
```

- `type`: 0 console, 1 screen, 2 chair, 3 desk, 4 bed, 5 locker, 6 crate,
  7 medical table, 8 equipment cabinet, 9 machinery, 10 imported Kenney
  `computer-system.glb` console, 11 structural beam, 12 structural rib,
  13 pipe run, 14 vent duct, 15 industrial light, 16 storage rack,
  17 hazard marker, 18 floor grate.
- `room`: room ID.
- `x,y,z`: local millimetres from the room centre; `y` is the base height.
- `rotation`: 0/90/180/270 degrees.
- `scale`: 50–200 percent of the default dimensions.
- `material`: 0 standard, 1 bridge, 2 medical, 3 industrial, 4 cargo,
  5 science.
- `flags`: bit 0 no collision, bit 1 screen power on.

`arch/build-objects` emits a separate Glon block:

```text
header: magic(4711) version(1) units(1000) count        (4 cells)
record: id type room x y z rotation scale material flags (10 cells)
```

The approved architecture descriptor is unchanged. `arch/build-current`
still emits only rooms, connections, components, palette and spawn.

## Material roles

| Finish | Body | Trim | Accent | Pad | Screen |
|---|---|---|---|---|---|
| 0 standard | panel | trim-metal | door-armoured | blue-grey flat | cyan |
| 1 bridge | off-white panel | trim-metal | light panel | dark blue-grey | cyan |
| 2 medical | light panel | trim-metal | off-white panel | clinical light | clinical cyan |
| 3 industrial | light panel | trim-metal | door-armoured | dark grey | amber |
| 4 cargo | door-armoured | trim-metal | floor plate | dark grey | green |
| 5 science | off-white panel | trim-metal | light panel | blue-grey | green |

Roles: body, trim, accent, pad, dark, screen, light, UI, hazard. Textured roles
use the active palette surfaces with per-finish tints and a 0.45 m object UV
repeat; pad/dark are lit flat colours; screen/light/UI are unshaded
emissive/inset colours; hazard is a lit flat industrial yellow. World surfaces
keep their approved repeats and white tint. In palette 3, finish 3/4 therefore
read as metallic/ribbed industrial surfaces without new graphs.

## Definitions

### 0 — Computer console

- 1.30×0.75×1.30 m, collision 0.70×0.44 m; 22 primitive parts.
- Base, top, front fascia, rear riser, bezel, powered screen with UI bars,
  keyboard slab, keypad, kick plate and side trim.
- Screen faces local +z. Chairs sit on the +z side.

### 1 — Display screen

- 1.20×0.10×0.72 m default; no collision by default; 8 parts powered (4 off).
- Dark bezel, emissive screen with UI bars, bottom mount and rear bracket.
- `y` places the base height; wall screens typically use 1300 mm.

### 2 — Chair

- 0.62×0.62×1.05 m, collision 0.33×0.33 m; 13 parts.
- Base plate, pedestal cylinder, seat pad, back pad, two armrests, headrest.

### 3 — Desk

- 1.80×0.80×0.76 m, collision 0.92×0.42 m; 18 parts.
- Top, two side panels, modesty panel, drawer unit with three drawer lines,
  cable tray/plinth and front edge trim.
- Drawers face local +z.

### 4 — Bed

- 1.05×2.10×0.75 m, collision 0.55×1.08 m; 9 parts.
- Frame, mattress, blanket, pillow, headboard, footboard, under-bed drawer and
  side rails.

### 5 — Storage locker

- 0.80×0.55×1.95 m, collision 0.42×0.30 m; 9 parts.
- Body, plinth, door, handle, two vent fields, top trim. Door faces local +z.

### 6 — Cargo crate

- 0.90×0.70×0.75 m, collision 0.47×0.37 m; 10 parts.
- Solid body, four corner posts, top/bottom rails, recessed panel lines and a
  label plate. `y=750` stacks a crate on the floor crate.

### 7 — Medical examination table

- 0.90×2.05×0.95 m, collision 0.47×1.05 m; 10 parts.
- Pedestal, base, frame, pad, headrest, two side rails, under-table drawer and
  IV pole with arm.

### 8 — Equipment cabinet

- 1.10×0.55×1.80 m, collision 0.57×0.30 m; 9 parts.
- Body, plinth, two doors, two handles, instrument strip, status bar and top
  trim.

### 9 — Machinery unit

- 1.40×0.90×1.70 m, collision 0.72×0.47 m; 15 parts.

### 10 — Imported Kenney console

- CC0 `computer-system.glb` from the Kenney Space Station Kit; 306 vertices,
  176 triangles, one shared 512×512 colormap texture.
- Normalized to 1.30 m width; collision 0.65×0.50 m; same placement record,
  rotation, scale and tint path as the procedural console.
- Loaded once by the host and reused by every type-10 instance. See
  `assets/kenney-space-station/PROVENANCE.md` and
  `RENDERING-INVESTIGATION.md`.
- Base, body, top housing, four vent slats, control panel with powered screen,
  lever, three pipes and a side tank with sphere cap.


### 11 — Structural beam

- 2.40×0.22×0.24 m, collision 1.20×0.12 m; 8 parts.
- I-beam web, two flanges, proud end plates and three bolt plates. Normally
  ceiling-mounted with `flags` bit 0 set (no collision).

### 12 — Structural rib

- 0.22×0.24×2.80 m, collision 0.12×0.13 m; 9 parts.
- Vertical web, front/back flanges, base/top caps and four bolt plates. Used at
  170% scale for floor-to-ceiling cargo-bay ribs.

### 13 — Pipe run

- 2.00×0.40×0.50 m, collision 1.00×0.20 m; 13 parts.
- Three horizontal pipes, three wall brackets, end flanges, yellow valve wheel
  and a hazard label. Normally ceiling/wall mounted with collision disabled.

### 14 — Vent duct

- 2.00×0.40×0.40 m, collision 1.00×0.20 m; 12 parts.
- Rectangular duct, two proud end flanges, three hanger straps, dark bottom
  grille and five grille slats. Normally ceiling-mounted without collision.

### 15 — Industrial light

- 1.20×0.28×0.14 m, collision 0.60×0.14 m; 7 parts.
- Dark housing, emissive amber diffuser and inner strip, two end caps, two
  conduit stubs. Normally ceiling-mounted with collision disabled.

### 16 — Storage rack

- 1.60×0.60×2.00 m, collision 0.80×0.30 m; 14 parts.
- Four uprights, three shelves, four feet, rear cross-braces and a hazard label
  plate. Freestanding with collision.

### 17 — Hazard marker

- 1.20×0.40×0.02 m, collision 0.60×0.20 m; 5 parts.
- Dark base plate and four flat yellow stripes. Floor-level; collision is
  normally disabled. Used for equipment zones and the cargo-bay entrance.

### 18 — Floor grate

- 1.20×0.80×0.03 m, collision 0.60×0.40 m; 11 parts.
- Dark base, eight metal slats and two side rails. Floor-level; collision is
  normally disabled.

## Placement demonstration

`specs/spaceship.glon` uses **84 reusable object instances**: 35 in the six
clean rooms and 49 in the industrial cargo bay. The cargo bay uses 15 types:
seven existing types (console, screen, chair, locker, crate, cabinet,
machinery) and all eight industrial detail types. The layout is authoring data,
not a C room recipe. Glon's object emitter batches ten records per recursion
frame so the 84-record block does not grow the return stack; the block is 844
cells and the host records are 3,360 B.

`specs/spaceship-alt.glon` keeps a different 13-instance clean layout;
`spaceship-mixed.glon` keeps an empty object list for the procedural-annex
regression. All three descriptors repeat deterministically.

Object collision is scaled and rotated from the definition. Screens, lights,
ducts, pipes, beams and floor markers normally disable collision. The
navigation route, room centres and portal centres remain clear; the dry
coplanar audit reports zero box-face pairs for all 18 procedural definitions.

## Industrial composition

The cargo bay (room 5, palette 3) contains 8 ribs, 4 overhead beams, 2 pipe
runs, 2 vent ducts, 4 industrial lights, 2 racks, 7 hazard markers, 3 floor
grates, 9 cargo-crate instances, 2 machinery units, 2 equipment cabinets,
1 locker, 1 console, 1 chair and 1 wall screen. Crates are scaled/stacked with
the existing definitions; no cargo-container type was needed. See
`INDUSTRIAL-CARGO-BAY.md` and `INDUSTRIAL-MATERIALS.md`.
