# GCS-12 final rendering corrections

**Status:** implemented and automatically verified; physical Windows visual
assessment pending. This is a bounded correction to the accepted Phase B1
baseline, not a renderer replacement or PBR integration.

## Scope

Corrected in the existing cargo bay only:

- non-square/aspect-correct floor UVs;
- excessive wall texture repetition and visible texture panel seams;
- generic independent horizontal/vertical UV scale and offset parameters;
- equipment control/indicator texture use;
- bright metallic trim;
- bounded unshaded emissive display/indicator/light-strip surfaces.

No architecture, object catalogue, collision, navigation, parser/evaluator,
frozen S1, GC, managed memory map or Android target changed.

## Texture mapping

Glon retains material selection and mapping authority. The C scene supplies
generic resource parameters; no QUOD-specific branch was added to C.

- Imported images still retain their original dimensions and RGBA/alpha.
- `repeat_x` and `repeat_y` are independent material parameters. Missing axes
  fall back to `repeat`.
- `uv_offset_x` / `uv_offset_y` sample a bounded sub-rectangle of the texture.
  This is used to avoid repeating the bulkhead texture's border columns.
- `tint=r,g,b` modulates an image material without changing the source file.

Cargo values:

| Surface | Material | Mapping |
|---|---|---|
| Floor | 192x128 QUOD floor | `repeat_x=3.2`, `repeat_y=2.133333`, preserving 3:2 image aspect |
| Wall/panel/ceiling | 128x128 bulkhead | `repeat=0.8`, `offset=0.10,0.10`; one low-frequency plate rather than a tiled framed panel |
| Trim/vent | 64x64 vent | `repeat=1.4`, `tint=134,140,148`, offset 0.05 to reduce reflected brightness |
| Container | 64x64 container | `repeat=1.6`, near-neutral tint |
| Screen/control | 64x64 control | `emissive=1.0`, screen role |
| Indicator | 31x49 alpha indicator | `emissive=1.0`, indicator/UI role |
| Light strip | 11x89 alpha light strip | `emissive=1.0`, light role |

Cargo structural ribs, overhead beams and service runs now use the darker
machinery finish instead of the light bulkhead texture, removing the previous
bright metallic ribs. This is scene mapping in `spaceship-quod.glon`; the global
finish table was restored to the B1 mapping, so clean rooms stay pixel-identical.

The wall still meets real geometry seams; those are architecture, not texture
seams. The texture-frame duplication was removed by the cropped/low-repeat
mapping. This correction deliberately does not alter wall geometry.

## Emissive surfaces

Existing raylib immediate-mode textured quads were sufficient. No new renderer,
deferred pass, PBR material or illumination system was added.

- Generic `emissive=<0..4>` material parameter; the C scene uses `1.0`.
- Generic role names `screen`, `light`, `indicator` are palette-selected.
- Object finish roles map display/indicator/light parts to those surfaces only
  when the material provides a texture and emissive value.
- Imported and OpenKTG materials use the same path; B uses procedural control/
  indicator graphs, C uses QUOD control/indicator/light-strip images.
- The textured surface is drawn unshaded, preserving the source colours/alpha;
  powered-off parts are dimmed.
- **Appearance only:** emissive surfaces do not illuminate surrounding geometry.
  The existing vertex lighting and point-light approximation are unchanged.
- If no emissive texture/surface is present, the previous flat unshaded role
  colour remains the fallback.

## Verification evidence

- `evidence/comparison/C-correction-before-after.png`: same cameras, Phase B1 C
  versus corrected C for entrance, machinery and indicator/console views.
- `evidence/comparison/C-corrected/`: corrected C frames.
- `evidence/comparison/B-corrected/`: corrected procedural B frames.
- `evidence/comparison/C-detailed-simple-contact-sheet.png`: detailed versus
  simplified cabinet/machinery/console at identical dedicated cameras.
- `evidence/comparison/C-simple-corrected/`, `B-simple-corrected/`: simplified
  corrected renders.
- Material tests: C has 11 decoded images/11 paths, 426,760 B CPU, three
  emissive materials with zero missing providers; the two-path sharing test
  still decodes two images.
- Clean compartments, architecture, collision and navigation are unchanged;
  arch/object/grid/frozen checks are in `evidence/tests/`.

## Resource and performance measurements

| Item | C corrected | B corrected |
|---|---:|---:|
| QUOD PNG files included | 11 (all used) | — |
| QUOD asset disk bytes | 96,237 | — |
| Decoded images / CPU | 11 / 426,760 B | 0 / 0 B |
| Total texture bytes | 3,310,344 B | 3,850,240 B |
| Material prepare (bench) | 155.691 ms | 178.686 ms |
| Benchmark average | 20.480 ms, 48.8 FPS | 21.142 ms, 47.3 FPS |
| Benchmark p95 | 25.415 ms | 27.724 ms |
| Startup | 777.589 ms | 720.135 ms |
| Objects / boxes / triangles | 84 / 1,797 / 22,016 | same |

These are host measurements, not a Windows hardware claim. The extra light-strip
texture and emissive draws are small; the corrected scene remains within the
existing experiment capacity.

## Limitations

- Emissive is appearance only; no bloom, light propagation or illumination.
- sRGB/linear conversion remains a separate decision; source images are sampled
  in raylib's working space and tinted by the existing lighting terms.
- No normal maps, PBR channels, specular probes or dynamic shadows.
- Wall geometry seams remain; changing them would alter accepted architecture.
- Alpha is used by unshaded indicator/light surfaces, but general alpha-mask
  composition and alpha-tested illumination are not implemented.
- The lighting-probe idea is a separate, unapproved proposal:
  `LIGHTING-PROBE-PROPOSAL.md`.
