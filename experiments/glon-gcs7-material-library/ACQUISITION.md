# Recipe acquisition and provenance

## Method

The GCS-6 engine is frozen. Acquisition only downloads source graphs/assets,
inspects their node structure, and translates graph mathematics into ordinary
GCS OpenKTG records. Source files are retained under `references/`; runtime
recipes use no bitmap textures.

`tools/inspect_ptex.py` recursively prints Material Maker `.ptex` node names,
types, parameters and connections. `tools/build_library.py` emits the translated
recipes; `tools/measure_library.py` measures the frozen engine outputs.

## Sources actually inspected/acquired

### A. Farbrausch / OpenKTG

- `fr_public` revision `8c8f82c2ae01133370e649bbc05916e7aceecadd`, public domain.
- Acquired references: `ktg/demo.cpp`, `ktg/README.md`, `ktg/LICENSE`.
- The demo supplies published operator combinations for noise, cells, glow
  rectangles, normals and bump lighting. It is a reference for combinations, not
  an industrial material recipe library.
- Werkkzeug3 `.k` project data (e.g. kkrieger/debris/theta) exists in the upstream
  repository, but no compatible W3TEXLIB runtime or extractor was available in
  this environment. Binary `.k` files were not imported or claimed as extracted
  recipes. This is a documented limitation, not a silent gap.

### B. Freeman's Library for Material Maker

Page: https://yosoyfreeman.github.io/materials/freemans-library-for-material-maker/  
Asset library: https://www.materialmaker.org/materials?search=freeman&type=material  
Author: Yo Soy Freeman. **CC0**, patterns cover 4×4 m.

Downloaded via the public Material Maker API and retained as executable `.ptex`:
`Steel_01` (770), `Iron_01` (766), `Rust_01` (769), `Paint_01` (767),
`Copper_01` (765), `Concrete_01` (764), `Plastic_01` (768), `Wood_01` (771).
The author's CC0 512×512 previews are retained for comparison. See
`references/freeman/PROVENANCE.md` and `SHA256SUMS`.

This is the primary source for brushed steel, corroded steel and worn paint
translations. Copper/concrete/plastic/wood were inspected but rejected as
non-target materials for the industrial spacecraft set.

### C. Material Maker examples

Project: https://github.com/RodZill4/material-maker  
Revision: `7d6daae3c74c09720afe4138ce09699ab3591ce1`; **MIT**.  
Acquired executable `.ptex`: `metal_pattern`, `metal_pattern_2`,
`metal_pattern_3`, `floor1`, `floor2` under `references/material-maker-examples/`.
No original rendered maps were available without the Material Maker/Godot
runtime; source graph parameters and node structures were obtained and recorded.
They inform aluminium, floor, bulkhead and door translations.

Material Maker's community library contains contributions under mixed licences;
only the CC0 Freeman assets above were imported. No blanket assumption was made
about community licences.

### D. Tuxalin procedural tileable shaders

Project: https://github.com/tuxalin/procedural-tileable-shaders  
Revision: `3b867954908418427683f705671b236db0454235`; **MIT**.  
Acquired mathematical references: `patterns.glsl`, `noise.glsl`, `fbm.glsl`,
`cellularNoise.glsl`, `warp.glsl`. These provide complete tileable pattern/noise
equations and parameter behaviour. They are not a ready-made material graph and
are not executed at runtime.

### E. Other published material

Book of Shaders, generic GLSL material examples and demoscene effect descriptions
were inspected as background. They generally provide operators or isolated
effects rather than complete industrial material graphs, and some are under
share-alike/non-commercial terms. They are not redistributed or used as runtime
recipes. The acquisition prioritised executable graphs with clear permissive
licences.

## Provenance decision

- Executable source recipes acquired: Freeman `.ptex` (CC0), Material Maker
  example `.ptex` (MIT).
- Mathematical descriptions acquired: Tuxalin GLSL (MIT), OpenKTG demo/public
  domain.
- Reference previews retained: Freeman CC0 previews.
- No bitmap texture is a runtime dependency.
- No W3TEXLIB or Werkkzeug editor was imported.
