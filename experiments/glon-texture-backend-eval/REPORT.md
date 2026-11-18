# Farbrausch texture-library feasibility evaluation

Status: investigation complete; **no texture backend committed**. Awaiting
architectural review before choosing a backend.

Upstream: https://github.com/farbrausch/fr_public, commit
`8c8f82c2ae01133370e649bbc05916e7aceecadd` (2017-04-09).

This branch is deliberately separate from GCS-5. GCS-5 remains preserved on
`glon-gcs5-texture-graphs` at `476163f`; no GCS-5 code or frozen-S1 file was
changed by this investigation.

## Executive result

- **OpenKTG is practical.** It builds independently on Linux with CMake, has a
  tiny public-domain implementation, no OS dependencies and a straightforward
  C++ API. A native probe and a C-ABI adapter both generated textures; repeated
  generation produced the same hash.
- **W3TEXLIB is not practical as a cross-platform backend in its current
  form.** It is Windows/MSVC/GDI-specific, uses MSVC-only types and x86 inline
  assembly, does not compile with g++ on Linux, and is tied to Windows font
  APIs for text. Its Windows build was not available here to verify.
- **Recommendation:** evaluate a bounded OpenKTG adapter as the preferred
  backend, keeping the GCS declarative recipe layer and feeding glyph masks
  externally. Do not import Werkkzeug3 or its authoring environment. Do not
  adopt either library until the architecture is reviewed.

## 1. Standalone compilation

### OpenKTG

Linux: **yes**, verified.

```sh
cmake -S ktg -B /tmp/opencode/ktg-build -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/opencode/ktg-build -j2
```

Both `libOpenKTG.a` and the demo built with GCC 11.4. No source patches.
Windows: source is portable C++ with supplied Visual Studio 2010 solution and
CMake; expected to build with MSVC, but **not verified** because no Windows
compiler/toolchain is installed. The library itself has no Windows APIs.

### W3TEXLIB

Linux: **no**, not independently. Its supplied Makefile invokes Microsoft
`cl.exe`/`lib.exe`; `_start.cpp` includes `windows.h`/`olectl.h` and links
`gdi32`, `user32`, `ole32`, `oleaut32`; `_start.cpp` implements fonts through
GDI; `_types.cpp` uses MSVC inline x86 assembly; `_types.hpp` uses `__int64`,
`__w64`, `__forceinline`, `__declspec`. A g++ probe fails immediately at those
types and the assembly. It could be ported, but that is a nontrivial fork, not
an independent library build.

Windows: **expected yes** with MSVC (project files are supplied), but not
verified here. The Windows path is the only supported path in practice.

## 2. Footprint

OpenKTG:
- `gentexture.cpp` 1,437 lines; `gentexture.hpp` 178; `types.hpp` 120;
  demo 340.
- Linux static library **39,664 bytes**; demo **52,344 bytes**; standalone
  probe **48,368 bytes**.
- External dependencies: C++ runtime, libm, libc only. No window, file, image,
  font or graphics dependency.

W3TEXLIB:
- ~17,269 lines including `stb_image.c` (3,891 lines); 7 core translation
  units plus headers.
- Windows system dependencies: `gdi32`, `user32`, `ole32`, `oleaut32`; MSVC
  intrinsics and x86 assembly.
- Compiled size not measured (no Windows build). Data directory is **27 MiB /
  114 files**, including music, help, game projects and `.k` documents; it is
  not a small texture-only dependency.

## 3. Operators and semantics

### OpenKTG (13 operations)

- Generators: `Noise` (gradient input, frequency x/y, octaves, fadeoff, seed,
  white/bandlimited and direct/abs/normalized modes), `GlowRect` (glowing
  rectangle/parallelogram), `Cells` (Voronoi-like cells from centres).
- Filters: `ColorMatrixTransform`, `CoordMatrixTransform` (affine coordinate
  mapping with wrap/clamp/filtering), `ColorRemap`, `CoordRemap`
  (distortion/remap), `Derive` (gradient or normal map), `Blur`.
- Combiners: `Ternary` (lerp/select), `Paste` (affine paste with add/sub/mul/
  min/max/alpha/pre-alpha/over/multiply/screen/darken/lighten), `Bump`
  (normal-mapped Blinn-Phong-style lighting), `LinearCombine`.
- Sampling helpers: nearest/bilinear/filtered/gradient.

Power-of-two dimensions; 16-bit RGBA channels; no built-in serialized recipe
format, no glyph/text operator, no direct tile/emboss operator. Tiling can be
expressed with wrap coordinate transforms; emboss can be approximated with
Derive/Bump. It is explicitly a reference implementation, not optimized.

### W3TEXLIB (roughly 30 texture operators)

`Flat`, `Perlin`, `Color`, `Merge`, `Format`, `GlowRect`, `Dots`, `Blur`,
`Mask`, `HSCB`, `Rotate`, `Distort`, `Normals`, `Light`, `Bump`, `Text`, `Cell`,
`Gradient`, `Range`, `RotateMul`, `Twirl`, `Sharpen`, `Import`, `ColorBalance`,
`Unwrap`, `Bricks`, `Bulge`, `Paste`, `VectorPath` (plus a duplicate GlowRect
entry and a disabled Wavelet entry).

This is a richer authoring set, particularly `Text`, `Distort`, `Twirl`,
`Bulge`, `Normals`, `Light`, `Bump`, `Bricks`, `Cell` and `Perlin`. The cost is
the Windows/MSVC implementation and much larger source/data footprint.

## 4. Required capabilities

| Capability | OpenKTG | W3TEXLIB |
|---|---|---|
| Glyph/text | No glyph/text; accepts an externally generated mask | `Text` via Windows GDI fonts; optional embedded glyph blob |
| Transformations | Affine `CoordMatrixTransform`, rotate/scale via matrices | Rotate, RotateMul, Paste, Format |
| Blending | Ternary, Paste combine modes, LinearCombine | Merge, Add/Multiply (mesh side), Paste, Color/Mask |
| Noise | White/band-limited noise, cells | Perlin, Dots, Cell, Bricks, noise modes |
| Distortion | CoordRemap, affine coordinate remap | Distort, Twirl, Bulge, Displace |
| Lighting | `Bump` with normals | Light/Bump, normals |
| Normal maps | `Derive(DeriveNormals)` | Normals (2D/3D/tangent modes) |
| Tiling | Via wrap transforms | Paste/Gradient/Rotate/Paste; no single canonical tile op |
| Emboss | Approximate with Derive/Bump | Bump/Light; no dedicated emboss |

Both lack a built-in deterministic recipe cache/resource budget; the GCS
adapter would have to provide topology validation, caching, conversion and
bounds.

## 5. Existing recipes/resources

- **OpenKTG:** no project/recipe files and no serialization format. The demo
  contains a hardcoded example only. Recipes would need to be expressed through
  the adapter (which is acceptable for the GCS declarative layer).
- **W3TEXLIB:** `werkkzeug3/data` contains `.k` project documents (examples:
  `kkrieger.k`, `debris_*.k`, `theta_final.k`, `examples.k`, `simple example.k`)
  and `W3TextureContext::Load`/`Calculate`/`GetImageByName` is the intended
  extraction path. Strings reveal named materials/textures such as
  `materials2`, `generation*`, `skybox.stars`, `roehren`, `chaos`, `smoke`,
  `kkrieger`, `debris`. Extraction is technically possible **only after a
  working W3 library build**; the data is 27 MiB and mostly game content, not a
  clean texture recipe pack.

## 6. Licensing

- **OpenKTG:** `ktg/LICENSE` — public domain (Fabian "ryg" Giesen). No bundled
  fonts or external assets. Cleanest option.
- **W3TEXLIB code:** `werkkzeug3/LICENSE.txt` — BSD-style 3-clause terms
  (copyright 2002–2012, Dierk Ohlerich et al.). Retain notice/licence.
- **W3 data:** `werkkzeug3/data/LICENSE` — CC-BY 3.0, including music and game
  project data; attribution required. This is not a blanket public-domain
  asset grant.
- **W3 fonts/text:** no fonts are bundled; `Text` uses OS-registered fonts via
  GDI. Using it makes output dependent on installed font/version; embedding
  glyph outlines still inherits the font's licence and must be reviewed.
- **W3 editor docs:** `werkkzeug3/data/help/license.html` is a restrictive
  Texture Edition EULA (including restrictions on generated binary files).
  Repository source has its own BSD licence, but the mixed tool/data licensing
  needs legal review; do not assume the whole repository is BSD.

## 7. Determinism, memory, bounding

OpenKTG:
- Probe: external 8×8 R mask → affine transform → bandlimited noise → screen
  composite → normals → bump → blur, 256×256.
- Repeated generation hash identical (`6dc8e91b`, 16-bit FNV over RGBA16).
- Uses fixed Perlin table/seed; floats/transcendentals remain a cross-platform
  caveat.
- 16-bit RGBA = 8 bytes/pixel, so 256² = **524,288 bytes/image**. 16 live
  images ≈ 8 MiB; the probe's process maximum RSS was ~9.2 MiB. OpenKTG has no
  built-in node/time/memory cap; adapter must cap graph count, nodes, size,
  intermediate images and cache entries.
- Reference speed: demo reports **50.248 ms/tex** for its multi-layer 256²
  example; a single probe run was ~0.05 s including startup. Startup-only use
  may be acceptable, but this is slower than the custom GCS-5 generator's
  ~11–20 ms batch measurements.

W3TEXLIB:
- Determinism is not established across platforms: GDI font rendering, OS font
  availability, MSVC intrinsics/x86 assembly and internal seeds all matter.
- 64-bit-per-pixel `GenBitmap` storage (8 bytes/pixel) with no built-in budget;
  large `.k` data and text blobs increase memory.
- Resource bounding would require adapter limits and possibly source changes;
  not a drop-in bounded generator.

## 8. C-compatible adapter

Feasible for OpenKTG. The library API is C++ (`GenTexture`, `Pixel`) but has no
complex ownership beyond RAII classes. The probe contains a thin
`extern "C"` adapter:

```c
int ktg_probe_generate(unsigned char *rgba, unsigned int *hash_out);
```

- C consumer compiled with `gcc`; adapter compiled as C++; linked with g++ and
  `libOpenKTG.a`.
- Result: exit 0, RGBA8 output and hash; image
  `evidence/openktg-c-adapter.png`.
- A production adapter would expose an opaque context, bounded graph operations,
  material/texture cache, 16-bit→8-bit conversion and raylib upload. It would
  not expose `InitTexgen` globally or Python/C++ objects to the host.

W3TEXLIB also has a C++ class API and could theoretically take a C wrapper, but
the Linux port and Windows-only font/GDI path are the blocking issues.

## Standalone test

Files:
- `probe/ktg_images.cpp` — native OpenKTG operation-chain probe; writes
  composite, normals and final images.
- `probe/ktg_c_adapter.cpp` + `probe/ktg_c_adapter.h` + `probe/probe_main.c` —
  C-ABI generation probe.
- `evidence/openktg-composite.png` — external glyph mask + noise.
- `evidence/openktg-normals.png` — OpenKTG normal-map output.
- `evidence/openktg-sample.png` — Bump/Blur result.
- `evidence/openktg-c-adapter.png` — C-adapter output.
- `evidence/linux-build.txt`, `evidence/probe.txt`.
- W3 portability evidence and upstream licences under `evidence/`.

The probe uses the same 8×8 R bitmap as GCS-5 only to prove that external glyph
masks can feed OpenKTG; OpenKTG itself has no font/glyph generator.

## Recommendation / decision requested

1. **Approve an OpenKTG adapter spike** behind the existing GCS declarative
   material boundary, with hard caps (4 graphs, 16 nodes, 256², bounded cache)
   and external glyph masks. Preserve GCS-5 behavior/recipes during migration and
   compare pixel/visual output before replacing custom operators.
2. **Do not adopt W3TEXLIB as the cross-platform backend.** It needs a
   Windows-specific port/fork, and its font/data licences require review. Only
   revisit it if Windows-only reuse of existing `.k` recipes becomes a hard
   requirement and the extraction/font strategy is approved.
3. **Do not import Werkkzeug3.** The authoring environment is unnecessary for
   the GCS host path.
4. **Do not commit a texture backend yet.** This branch contains only the
   investigation, probe sources and evidence. Await architectural review.

GCS-5 remains intact at `476163f`; frozen S1 and scene compatibility were not
touched.
