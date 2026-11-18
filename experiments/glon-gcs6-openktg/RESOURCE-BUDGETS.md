# GCS-6 OpenKTG resource budgets and measurements

All limits are adapter limits; upstream OpenKTG has no comprehensive graph
budget. Values below are measured on the tested Linux/WSLg raylib 5.5 build.

## Configured limits

| Limit | Value |
|---|---:|
| Texture size | 256 × 256 only |
| Graphs per scene | 8 |
| Nodes per graph | 32 |
| Live OpenKTG image bytes | 8 MiB |
| Retained final RGBA8 bytes (display + normal data) | 2 MiB |
| Unique final materials | 8 |
| OpenKTG internal image | 524,288 B (256² × RGBA16) |
| Final RGBA8 image | 262,144 B (256² × RGBA8) |
| Repeat range | 0.05..16 metres/texture |

`OKTG_MAX_GRAPHS` was raised from the earlier suggested four to eight because
the experiment requires five distinct acceptance materials plus a separate
normal-map graph. This is recorded as an experiment-specific adjustment, not a
change to a Glon capacity or the 65,536-cell map.

## Accounting

For every graph, the adapter computes node liveness from all references and the
output. It adds:
- 524,288 B for each live intermediate image;
- 2 × 256 × 8 B = 4,096 B for OpenKTG `Blur` scratch rows;
- `count × sizeof(CellCenter)` for `Cells` centres (1,024 B at count 64);
- 4 KiB safety/allocator allowance.

Checked arithmetic rejects the graph before multiplication overflow. The host
checks final-image bytes before allocation and rejects if the retained final
images would exceed 2 MiB.

## Measured scene (`scene-openktg.gcs`, 6 graphs)

- final CPU images: 1,572,864 B (6 × 262,144)
- measured peak intermediate: **2,101,248 B** (4 live images + 4 KiB)
- measured operator scratch peak: **4,096 B** (blur)
- generation: ~112.4 ms; preparation including validation/cache: ~113.8 ms
- graph cache: 6 unique, 0 hits, 6 misses
- GPU estimate without mipmaps: 1,572,864 B
- GPU estimate with generated mipmaps: 6 × 349,525 B ≈ 2,097,150 B
- normal map: one 262,144 B auxiliary RGBA8 image (`vent-grille-normal`)

## Smaller measurements

| Graph | Peak intermediate | Scratch |
|---|---:|---:|
| `probe` (single noise) | 528,384 B | 0 |
| `stage-glyph` | 528,384 B | 0 |
| `stage-transformed` | 1,052,672 B | 0 |
| `stage-tiled` | 1,052,672 B | 0 |
| `stage-relief` | 1,576,960 B | 0 |
| `control-surface` (after reduction) | 1,576,960 B | 0 |
| `bulkhead` | 2,101,248 B | 0 |

## Cleanup and failure

- Intermediate `GenTexture` objects are owned by `std::unique_ptr` and released
  when their last consumer has run; the selected output is retained until copy.
- A failed validation/generation returns non-zero; `material_cleanup()` unloads
  any image/texture allocated for the scene.
- `material_cleanup()` releases OpenKTG images, raylib textures, meshes and cache
  entries on reload/close.
- Repeated `--oktg-test` runs produce identical hashes and do not grow resources.
- No generation occurs during frames; textures are prepared at scene load.

## What the budget does not prove

The adapter counts visible `GenTexture` allocations and known scratch. OpenKTG
does not expose a custom allocator for every internal allocation, so this is not
a formal allocator-level hard guarantee. It is a bounded, checked adapter around
the verified implementation. The only large known internal scratch is the blur
row buffer; center construction and the static Perlin table are small and
accounted separately. Unknown future upstream allocation changes require review.

## Post-freeze acceptance

`scene-openktg-accept.gcs` (new graph after freeze):
- final CPU images: 524,288 B; peak intermediate: 2,625,536 B; scratch 4,096 B;
- generation ~37.5 ms; graph hash `16779fc2`; normal-map hash `d1d587ef`;
- loader 43,316; existing door/switch and save/reload tests passed.
