# GCS-6 assessment

## Result

**Implemented and automatically verified as a bounded prototype.** OpenKTG is
vendored unchanged, built as a C++ static library, exposed via a thin C adapter,
and selected per material without changing GCS-4/GCS-5 recipes or Glon behaviour.
A post-freeze scene/material is recorded in `NO-CODE-FREEZE.txt` and
`evidence/openktg-accept/` (see below). **No-code acceptance passed:** the new
`scene-openktg-accept.gcs` graph produced hash `16779fc2` (normal `d1d587ef`),
`OKTG PASSED`, `SCENE ... PASSED`, loader `43316->43316`, and all frozen hashes
were rechecked unchanged.

## Integration and provenance

Upstream `fr_public` revision `8c8f82c2ae01133370e649bbc05916e7aceecadd`, path
`ktg/`, public domain. Imported files are unmodified; SHA-256s are in
`third_party/openktg/SHA256SUMS`. The build uses GCC C++11 with `-fwrapv` to
define upstream's intentional fixed-point overflow. W3TEXLIB/Werkkzeug3 and its
authoring environment were not imported.

## Backend boundary

Materials select `type=graph` (GCS-5) or `type=openktg` (GCS-6); the
`backend=openktg` alias is accepted. Validation, graph liveness, cache identity,
pixel conversion, budgets and cleanup are host responsibilities. OpenKTG never
executes in Glon's per-frame loop; static textures are generated at scene load
and only uploaded/used during rendering.

## Operations and formats

OpenKTG is used for noise, cells, coordinate transforms/tiling, Paste blending,
CoordRemap distortion, Blur, DeriveNormals, Bump lighting, ColorMatrix
colourisation and GlowRect panels. The adapter adds deterministic sources for
flat/gradient/glyph and a grid wrapper for GlowRect; these are documented as
adapter-owned rather than claimed as upstream operators. Full semantics and
bounds: `OPENKTG-OPS.md`, `openktg-ops.json`.

## Pixel conversion

OpenKTG images are RGBA16 (`Pixel`), with 8-bit source expanded by `v*257`; the
adapter converts to RGBA8 with `channel >> 8`. There is no gamma conversion.
Normal maps are treated as data (R=X, G=Y, B=Z) and are not rendered through a
normal-mapped shader. Min (0), mid (128) and max (255) conversion tests pass
exactly.

## Determinism, cache and resources

`scene-openktg.gcs` has 6 graphs / 6 cache entries:
- graph hashes: vent `66a8305e`, grille-normal `ee294f9f`, weathered `680ec827`,
  bulkhead `8ff54004`, floor `1b4539f3`, control `a0baeda8`;
- final CPU image bytes 1,572,864; measured peak intermediate 2,101,248;
- scratch peak 4,096 (blur); generation ~112 ms; repeated hash identical.
- `scene-openktg-test.gcs` demonstrates duplicate graph sharing: 3 definitions,
  2 cache entries, 1 hit.
- `scene-openktg-stages.gcs`: glyph `81a55545`, transformed `d5ac0c05`, tiled
  `b49fe605`, relief `e5c06c89`.
- GCS-4 hashes remain `a3031153`, `d6cd7614`, `1ab09b52`; GCS-5 hashes remain
  `414a5e18`, `f1264c25`, `86d9fec5`.

Limits: 256², 8 graphs, 32 nodes, 8 MiB live, 2 MiB retained RGBA8. Liveness and
known scratch are checked with overflow-safe arithmetic; upstream allocator-level
hard guarantees are not claimed. See `RESOURCE-BUDGETS.md`.

## Visual evidence and evaluation

- `evidence/openktg/` — main spacecraft room, door/reload and close-ups.
- `evidence/openktg-textures/` — all six generated textures including normal map.
- `evidence/openktg-stages/` — glyph, transform, tile, relief.
- `evidence/openktg-multiroom/` — two room sizes with one grille material.
- `evidence/comparison/room-comparison.png` — GCS-3 flat, GCS-4 fixed, GCS-5
  graphs, GCS-6 OpenKTG using the same 10×8 room geometry where practical.
- `evidence/comparison/closeup-comparison.png` — wall/floor/panel close-ups.

Visual result: the OpenKTG surfaces are materially richer than flat GCS-3 and
more mechanically varied than the fixed GCS-4 families; GCS-5 remains the
lightweight deterministic graph backend. OpenKTG is not automatically superior:
some glows are bright/flat, the glyph appears as an engraved motif, floor plates
are large, and high-frequency grille patterns still show aliasing at distance.
The comparison is a visual assessment, not a claim that more operators imply
better art.

## UV / repeat findings

The renderer already uses world-scale UVs based on box dimensions divided by the
material `repeat`; collision is independent. Tests on the 12×9 and 10×8 rooms use
the same material and show consistent pattern scale, while close-ups show grid
plates and grille bars without geometry-driven stretching. Mipmaps plus
trilinear filtering reduce distance aliasing; they do not eliminate all moiré or
corner seams. `repeat` is metres per texture. Actual normal-map shader lighting
is not implemented; baked Bump lighting is used instead.

## Benchmark (matched geometry, 600 frames, 5 runs; medians)

| Scene | Avg | p95 | Draw | Scene load | Glon | Config |
|---|---:|---:|---:|---:|---:|---:|
| GCS-3 flat matched room | 10.755 | 17.006 | 10.236 | 13.673 | 0.518 | 1,436 B |
| GCS-4 fixed `scene-material-accept` | 11.207 | 17.616 | 10.570 | 25.135 | 0.621 | 1,948 B |
| GCS-5 3-graph `scene-texture-graph` | 11.002 | 16.911 | 10.483 | 38.689 | 0.510 | 7,716 B |
| GCS-6 OpenKTG room | 11.219 | 17.001 | 10.697 | 99.867 | 0.517 | 44,172 B |
| GCS-6 OpenKTG multi-room | 11.644 | 17.600 | 11.112 | 36.064 | 0.530 | 44,624 B |

Steady-state frame time is essentially unchanged from GCS-5/GCS-4 in this run.
OpenKTG adds startup generation (~112 ms for six graphs) and a larger recipe
struct. Executable 1,817,880 B; OpenKTG object 38,752 B; adapter 24,600 B;
upstream static library 39,664 B. GCS-6 adds the C++ runtime (`libstdc++`,
`libgcc_s`) which GCS-5 did not link. No performance improvement is claimed.
Raw output: `evidence/performance.txt`.

## Windows

The adapter is portable C++11/C and upstream OpenKTG has no OS dependency. No
x86_64-windows-gnu/MSVC toolchain or Windows raylib/DLL set is installed here;
no Windows build or execution was attempted. MSVC may need equivalent
fixed-point wrap semantics and a C++11 runtime; MinGW/Zig were not tested.

## Remaining limitations / architectural decisions

- No actual normal-mapped shader; normal maps are data and baked Bump is shown.
- No PBR, deferred renderer, animation or state-dependent materials.
- GlowRect panels are adapter-grid compositions, not a new upstream operator.
- Visual repetition/aliasing and bright flat glows remain; floor is a 2×2 large
  plate pattern at the chosen repeat.
- Upstream allocator-level hard bound is not proven; adapter bounds visible
  allocations and known scratch.
- Windows, physical gameplay acceptance and production authoring remain future
  work. No push, merge, tag or release.
