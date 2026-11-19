# Imported model provenance

## Source

- Kit: Kenney Space Station Kit
- Author: Kenney (www.kenney.nl)
- Licence: CC0 1.0 (public domain dedication)
- Source copy: `shorepine/kenney`, commit `3694c6879e487c108f55677be7dd2ca75b07cc3b`
- Paths: `3d/space-station/computer-system.glb`,
  `3d/space-station/Textures/colormap.png`
- Upstream project: https://kenney.nl/assets/space-station-kit

## File hashes and sizes

| File | Bytes | SHA-256 |
|---|---:|---|
| computer-system.glb | 17,552 | 87666d5211fdce8830d1abf55fab16bc21d67714d78f9525f1399c33c4cb54bb |
| Textures/colormap.png | 7,440 | 6ca023be9f12e8c2358fcf94320c8a894b4c05a3dd0bad1f5c268312053caca1 |

## Model properties

- Single mesh, single material, one 512×512 palette texture (`colormap.png`).
- 306 positions, 176 triangles.
- Bounding box: 0.90 m wide × 0.60 m high × 0.695 m deep; origin at floor.
- glTF 2.0 binary (`.glb`) with an external texture URI.
- Used as the imported console comparison in GCS-11 Phase B.

Glon selects this resource through object type 10 and still controls placement,
orientation, scale, finish tint and collision; the host loads it once as a
reusable raylib `Model`.
