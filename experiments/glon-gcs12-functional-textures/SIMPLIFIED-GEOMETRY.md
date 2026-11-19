# Simplified geometry experiment (Phase B1)

## Method

The three existing cargo objects are changed in
`specs/spaceship-quod-simple.glon`, not duplicated: same type, dimensions,
placement/orientation, collision-relevant bounds and behavioural interface. Bit
2 of the object flags selects a simplified draw path; `flags=4` or `flags=6`
keeps the original collision/power bits. The detailed originals are in
`specs/spaceship-quod.glon`; both specs have 84 objects and use the same cameras.

| Object | Original parts | Simple parts | Simple boxes | Approx. simple triangles |
|---|---:|---:|---:|---:|
| Equipment cabinet (type 8) | 9 | 5 | 5 | 60 |
| Machinery unit (type 9) | 15 | 6 | 6 | 72 |
| Computer console (type 0) | 22 | 5 | 5 | 60 |

The object descriptor is unchanged (10 cells / 40 bytes per record); simple and
detailed specs both have 84 objects and 3,360 host bytes. Texture memory is
unchanged between the two (3,300,352 B for C).

The simplified versions retain the outer silhouette, base/feet where relevant
and one recognizable face (panel/screen/vent). They do not attempt to reproduce
the detailed handles, pipe runs or support brackets.

## Evidence

- `evidence/comparison/C-simple/34-simple-cabinet.png` and `35-simple-machinery.png`,
  `36-simple-console.png` (QUOD textures, simple path).
- `evidence/comparison/B-simple/34...36...` (procedural palette, simple path).
- `evidence/comparison/simplified-contact-sheet.png` compares detailed C,
  simple C, simple B and actual Windows-rendered C.
- `evidence/comparison/C-simple/bench.log` and `B-simple/bench.log` measure the
  whole scene with the same 84 objects, not an isolated object.

## Result

- The cabinet and console silhouettes survive simplification well; their
  functional face carries most of the visual identity.
- The machinery unit loses useful depth without its pipe runs and top stack.
  Keep actual geometry for major protrusions and collision-relevant silhouette.
- The simplified spec keeps 84 objects but drops 30 parts, 25 boxes and 300
  triangles: 885 -> 855 parts, 1797 -> 1772 boxes, 22,016 -> 21,716 triangles.
  C-simple measured 18.50 ms / 54.1 FPS vs detailed 17.50 ms / 57.1 FPS at
  n=180; that difference is within the noisy whole-scene measurement and is not
  claimed as a speed-up. A renderer-level isolated sub-benchmark is still needed
  before claiming a production saving.
- No coplanar/z-fighting contacts were introduced: `--object-test` reports
  `coplanar_total=0` for the simplified spec; architecture/navigation passes.

**Status:** automated evidence only; awaiting manual visual assessment. Do not
replace cargo objects yet.
