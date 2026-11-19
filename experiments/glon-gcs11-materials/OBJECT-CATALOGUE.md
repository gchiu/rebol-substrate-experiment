# GCS-11 Phase B object catalogue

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
  `computer-system.glb` console.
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

Roles: body, trim, accent, pad, dark, screen, light, UI. Textured roles use the
active palette surfaces with per-finish tints and a 0.45 m object UV repeat;
pad/dark are lit flat colours; screen/light/UI are unshaded emissive/inset
colours. World surfaces keep their approved repeats and white tint.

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

## Placement demonstration

`specs/spaceship.glon` uses 43 instances across all seven rooms. The layout is
authoring data, not a C room recipe. `specs/spaceship-alt.glon` uses a
different 13-instance layout. `spaceship-mixed.glon` has an empty object list
so the procedural-annex regression stays unchanged.

Object collision is scaled and rotated from the definition. Screens disable
collision. The navigation route and room/portal centre checks are clear in
both authored layouts.
