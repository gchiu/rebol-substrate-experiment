# daivuk — How I made a shooter game in 64 KB

**Status:** external engineering reference, not a Glon milestone and not an
independently verified source-code review. The technical summary below was
supplied by the project owner from the talk; the video was not transcribed or
audited as part of this experiment.

- Source: https://www.youtube.com/watch?v=qht68vFaa1M
- Retrieved: 2026-11-19
- Topic: compact procedural resource construction and a small game VM.
- Constraint note: **Glon does not adopt the 64 KB executable-size target.**
  The relevant objective is resource-efficient construction, not competitive
  binary golf.

## Why this reference matters

The talk is a worked example of storing compact *instructions* for constructing
textures, geometry, models, audio and behaviour instead of storing complete
resources. That is conceptually close to Glon's OpenKTG material graphs,
declarative architecture/object descriptors and separation between Glon
application logic and native host capabilities.

It is also a reminder of what Glon does **not** yet have: a compact texture
instruction format evaluated at runtime, referenced brush groups with face
exclusion, lighting probes, skeletal/keyframe animation and a procedural audio
vocabulary. Those are future research candidates, not completed Glon features.

## Technique map

### Procedural textures

| External technique | Relationship to Glon | Status |
|---|---|---|
| Layered texture construction | OpenKTG graphs are a bounded DAG of operators; GCS-11 uses eight such graphs. | Partially supported |
| Full-surface, rectangular and rounded-rectangle coverage | Existing graph operators cover rectangular regions; rounded/recessed forms are approximated by graph operations and geometry. | Partially supported |
| Compact mirrored bitmasks for details | No mirrored-bitmask or decal-mask primitive is exposed in the GCS-11 adapter. Repeated details currently come from tiling and geometry. | Not implemented |
| Alpha, additive and multiply blending | OpenKTG graphs use colour/blend operations; the exact blend set is adapter-defined. No new operator was added for this experiment. | Partially supported |
| Layered fractal noise | Used by the GCS-7/GCS-11 recipes for surface variation. | Supported |
| Bevels, inner bevels and drop shadows | No first-class bevel/drop-shadow operator in the current adapter; geometry provides edge/recess cues. | Not implemented |
| Directional and diagonal tiling | Tiling and repeat control exist; diagonal hazard bands are currently flat geometry, not a texture. | Partially supported |
| Repeated vents, screws and decals | Vent grilles and fastener geometry are reused; no texture-decal system. | Partially supported (geometry) |
| Emissive texture regions | Glon uses unshaded emissive geometry (screens, light strips, indicators), not emissive texture regions. | Not implemented (texture); emissive geometry supported |
| Reuse of previously defined textures | Eight shared OpenKTG graphs are reused across four clean/industrial palettes. | Supported |
| ~164-byte wall texture instructions | No comparable byte-level texture instruction format; Glon retains baked 256×256 RGBA graphs (2,097,152 B for eight). The graph *definitions* total 3,907 bytes. | Conceptual analogue only |

### Geometry and level construction

| External technique | Relationship to Glon | Status |
|---|---|---|
| TrenchBroom brush authoring | Glon has no editor; architecture is authored as a Glon `.glon` spec. | Not implemented |
| Reusable referenced brush groups | Object definitions are reusable and instantiated by record; architecture rooms are explicit records. There are no referenced brush groups. | Partially supported (objects) |
| Shared geometry with instance-specific position/orientation | Object definitions are shared; instances carry position, 90° rotation, uniform scale and finish. Meshes are reconstructed per instance; no mesh cache/instancing. | Partially supported |
| Exclusion of invisible exterior faces | Rooms are rendered as interior surfaces; exterior faces are not generated. No general face-exclusion/occlusion system. | Partially supported |
| Compact rectangular walls/floors/ceilings | Rooms are axis-aligned rectangles with panel fields and portals. | Supported |
| Quantised geometry and UV encoding | Descriptor positions/angles are integer millimetres/degrees; procedural object parts use float primitives. No quantised mesh/UV format. | Partially supported |
| Geometry storage-cost visualisation | Diagnostics report box submissions, triangles, parts and host/object bytes; no per-brush cost visualiser. | Partially supported |

### Lighting

| External technique | Relationship to Glon | Status |
|---|---|---|
| Startup-generated light probes (~250k probes, 16 bounce rays, shader lookup) | Glon uses deterministic per-vertex ambient/point/bounce approximation at render time and emissive geometry. No probe volume, no bounce-ray generation, no shader lookup. | Not implemented |

This is a potential future research direction. It was deliberately not
implemented in the industrial cargo bay experiment.

### Models and animation

| External technique | Relationship to Glon | Status |
|---|---|---|
| Mirrored model geometry | One imported Kenney console is loaded; no mirrored/decimated model pipeline. | Not implemented |
| Quantised vertices and UV coordinates | Imported glTF is loaded by raylib at full float precision; procedural objects use primitive parts. | Not implemented |
| Compact vertex indices | raylib/glTF handles indices; no Glon-side compact index format. | Not implemented |
| Small skeletal hierarchies | No skeletal animation. | Not implemented |
| Interpolated keyframe animation | No animation system. | Not implemented |
| Animation layers/events for sound, effects, gameplay | No animation-event layer. | Not implemented |

### Procedural audio and music

| External technique | Relationship to Glon | Status |
|---|---|---|
| Layered synthesis (waveforms/noise/envelopes/filters/reverb/pitch/amplification) | No procedural audio vocabulary in GCS-11. | Not implemented |
| Reuse of sound definitions | No audio resource system in this experiment. | Not implemented |
| Compact tracker music | No music system in this experiment. | Not implemented |

### Execution architecture

| External technique | Relationship to Glon | Status |
|---|---|---|
| Game logic moved into a compact bytecode VM (Quote Script), assets in native code | Glon already separates Glon application logic (S1-derived VM/vocabulary) from native resource generation/rendering. Quote Script is a different VM and size strategy, not a Glon implementation. | Related architecture, not adopted |

## Potential applications in Glon

1. **Texture construction:** if an industrial material palette is approved, use
   layered OpenKTG construction for steel plate, grating and hazard stripes
   rather than adding complete images. Measure graph definition bytes, retained
   RGBA bytes, generation time and visual quality.
2. **Geometry vocabulary:** continue the reusable object-definition approach
   (beams, ribs, pipe runs, ducts, lights, racks, hazard markers, grates) and
   consider referenced detail groups or shared meshes only after measuring the
   current reconstruction cost.
3. **Lighting:** a separate probe experiment could compare startup-generated
   probes against the current per-vertex approximation in a large industrial
   compartment. Do not fold it into a material/object milestone.
4. **Animation:** small keyframe/skeletal machinery or actors could later reuse
   object-instance placement; no animation was added here.
5. **Audio:** layered procedural sound definitions and a tracker are future
   vocabulary candidates, not part of GCS-11.
6. **Behaviour:** Glon's existing VM/vocabulary split is already the relevant
   architectural lesson; no new bytecode VM is needed.

## Known limitations and unanswered questions

- The external summary is owner-supplied; exact operator implementations,
  compression formats and byte counts were not independently verified.
- The 64 KB executable target is not comparable to Glon's 65,536-cell reference
  map or the 2 MiB retained-texture budget.
- OpenKTG's adapter does not expose mirrored bitmasks, bevels, inner bevels,
  drop shadows or emissive texture regions as first-class operations. Whether
  to add them is a separate material-backend decision.
- No measurements exist for probe lighting, animation, audio or mesh caching in
  Glon; they remain proposals.
- A 164-byte wall texture instruction is not directly comparable to a baked
  256×256 RGBA graph (262,144 B retained) because the runtime evaluation and
  quality trade-offs differ.

## Suggested future experiments

1. **Adopted in the current GCS-11 extension:** three additional 256×256
   display graphs (`bulkhead-recessed`, `floor-industrial`, `steel-brushed`)
   raise OpenKTG from 2,097,152 B to 2,883,584 B (11 graphs). They are reused
   verbatim from GCS-7, without auxiliary normals. See
   `INDUSTRIAL-MATERIALS.md` for the technique/status matrix.
2. Mesh reuse/caching or GPU instancing for repeated industrial details, only
   after the vocabulary stabilises; measure box submissions versus GPU draw
   calls explicitly.
3. Light-probe experiment for a large industrial compartment; compare startup
   cost, memory and visual result with the current vertex approximation.
4. Quantised/instance-shared detail geometry (beams, pipe runs, racks) with
   explicit Glon placement and collision metadata.
5. Keyframe-animated machinery and, later, actors; keep animation and gameplay
   events in Glon-owned data.
6. Procedural audio vocabulary and tracker music, as a separate track.

## Capability summary

- **Supported:** Glon-authored architecture/object descriptors, reusable object
  definitions/instances, OpenKTG graph reuse, layered noise/colour/tiling,
  integer-millimetre descriptor quantisation, native/Glon responsibility split.
- **Partially supported:** texture construction versus baking, rectangular room
  encoding, face exclusion, geometry cost diagnostics, per-instance placement.
- **Not implemented:** mirrored bitmasks, bevel/drop-shadow texture operations,
  emissive texture regions, referenced brush groups, mesh caching/instancing,
  probe lighting, model animation, procedural audio/music, a Quote-Script-style
  VM.


## Current reuse after the GCS-11 extension

Implemented: layered graphs, recessed panels, repeated vent detail, directional
metal grain, restrained metallic noise and reusable graph construction. Partial:
fastener/socket suggestion via cells and glyph seams. Deferred/unsupported:
true bevel/inner bevel, emissive texture regions, mirrored bitmasks, mesh
caching/instancing, full lighting probes, animation and procedural audio. The
cargo lighting experiment is a bounded CPU vertex/occluder implementation, not
the probe system described in the talk.
