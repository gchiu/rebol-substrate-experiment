# Missing operator assessment

This is an inventory from the acquired source graphs. No missing operator was
implemented in GCS-7.

Ranked by demonstrated value to the acquired recipes:

1. **Threshold / step / curve**
   - Source: `tones_step` in Steel_01, Paint_01, Plastic_01; `smooth_curvature2`.
   - Why: hard worn-paint chips, plate seams, corrosion masks, metal/paint splits.
   - Current approximation: Colorize produces soft gradients only; `glowrect`
     gives rounded plate edges.
   - Benefit: largest quality unlock for worn paint, corrosion and panel seams.
   - OpenKTG equivalent: none exposed; no direct step function.

2. **Multi-stop gradient / color ramp**
   - Source: Freeman colorize nodes with 2–5 stops; Material Maker color ramps.
   - Why: rust, paint, steel color bands, edge highlights.
   - Current approximation: two-stop `colourise`.
   - Benefit: high; affects most materials. OpenKTG `ColorRemap` exists in the
     upstream library but is not exposed by the adapter catalogue.

3. **Domain warp with independent strength/control**
   - Source: `warp`, `multi_warp`, `tiler` in Freeman graphs.
   - Why: organic corrosion, paint wear, surface flow.
   - Current approximation: `distort` remap with one strength; no multi-scale
     warp or controlled offsets.
   - Benefit: high for corrosion/paint; medium for metal.

4. **Multi-noise/fBm with folds and per-octave control**
   - Source: `fbm2`, `fbm2_*` in all Freeman targets.
   - Why: multi-scale surface variation, worn paint, corrosion depth.
   - Current: OpenKTG `Noise` with frequency/octaves/fadeoff; no folds,
     derivatives, anisotropic scaling, or independent octave weights.
   - Benefit: high; would improve steel and corrosion.

5. **Anisotropic/tileable noise**
   - Source: `noise_anisotropic`, elongated fBm scale pairs (Steel/Iron/Wood).
   - Why: brushed grain, machining marks, wood-like flow.
   - Current approximation: transform/scale a noise texture; repeat/scale
     behavior differs.
   - Benefit: medium-high for brushed/machined metal.

6. **Pattern / bricks / bevel**
   - Source: Material Maker `pattern`, `bricks`, `bevel`, `fill`; Tuxalin
     patterns.
   - Why: floor plates, grilles, recessed panels, diamond tread.
   - Current approximation: `glowrect` grid and transformed glyphs; no hard
     mortar/bevel or exact repeated geometry.
   - Benefit: high for floor/grille/bulkhead; OpenKTG GlowRect is the closest
     available primitive but not equivalent.

7. **Normal blend / curvature**
   - Source: `normal_blend*`, `normal_map2*`, `smooth_curvature2`.
   - Why: layered relief without losing fine normals.
   - Current: one `normals` conversion and one `bump`; normal maps are data only,
     not shader-applied.
   - Benefit: medium; would enable richer relief if a normal shader is added.

8. **Material channel separation / PBR maps**
   - Source: Material Maker `Material` outputs albedo/roughness/metallic/normal/AO.
   - Why: source materials are PBR graphs; our host renders one display texture.
   - Current: color + baked Bump + auxiliary normal data; no roughness/metalness
     maps or real lighting response.
   - Benefit: high for physical plausibility; requires host/renderer work, not a
     texture operator.

OpenKTG already supplies Noise, Cells, CoordMatrixTransform, CoordRemap, Blur,
DeriveNormals, Bump, GlowRect and ColorMatrix; the adapter exposes these but not
ColorRemap. Missing items above are documented as future requirements, not
implemented in GCS-7.
