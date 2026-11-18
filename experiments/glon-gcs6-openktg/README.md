# GCS-6 — bounded OpenKTG integration

This experiment adds Farbrausch OpenKTG as an explicitly selected procedural
texture backend behind the GCS material interface. The existing GCS-4 fixed
materials and GCS-5 graph backend remain available and unchanged in syntax.

## Architecture

`GCS scene -> validated material interface -> {GCS-5 graph | OpenKTG adapter} ->
generated RGBA8 images -> raylib textures -> existing spacecraft surfaces.`

The host owns parsing, validation, budgets, caching, conversion, upload, UVs and
cleanup. Glon keeps component state, events, timing and links. OpenKTG is
compiled as a small C++ library and exposed through `oktg_adapter.cpp`; it never
runs inside Glon's interpreter loop.

## Upstream and provenance

- Repository: https://github.com/farbrausch/fr_public
- Revision: `8c8f82c2ae01133370e649bbc05916e7aceecadd`
- Imported path: `ktg/` (`gentexture.cpp`, `gentexture.hpp`, `types.hpp`,
  `LICENSE`), byte-for-byte upstream copies.
- License: public domain. See `third_party/openktg/PROVENANCE.md` and
  `SHA256SUMS`.
- No W3TEXLIB, Werkkzeug3 authoring environment, external bitmaps or fonts were
  imported.

## Build and run

Raylib 5.5 is built in `/tmp` (see prior experiment notes). OpenKTG is compiled
from the vendored source with `-std=c++11 -fwrapv` (the flag defines upstream's
intentional fixed-point overflow as wrapping; the source is unmodified).

```sh
make -C experiments/glon-gcs6-openktg -j2
cd experiments/glon-gcs6-openktg

make test
./build/glon-gcs6 --oktg-test scene-openktg.gcs
./build/glon-gcs6 --oktg-dump scene-openktg.gcs evidence/openktg-textures
GCS_CONFIG=scene-openktg.gcs ./build/glon-gcs6 --shots evidence/openktg
GCS_CONFIG=scene-openktg-multiroom.gcs ./build/glon-gcs6 --shots evidence/openktg-multiroom
```

## Scene and material syntax

```text
openktg industrial-wall size=256
oktg_node 0 op=noise freq_x=5 freq_y=4 octaves=5 fadeoff=0.55 seed=301 \
  mode=bandlimit,normalize low=55,62,70 high=180,190,200
oktg_node 1 op=glyph char=g scale=12
oktg_node 2 op=transform input=1 sx=4 sy=0.8 rotation=0
oktg_node 3 op=tile input=2 nx=2 ny=4
oktg_node 4 op=blend a=0 b=3 mode=screen amount=0.5
oktg_node 5 op=normals input=4 strength=1.2
oktg_node 6 op=bump input=4 a=5 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 \
  low=60,70,80 high=245,250,250
oktg_output node=6

material 0 type=openktg graph=industrial-wall repeat=2.5
surface wall material=0
```

`backend=openktg graph=<name>` is also accepted. `normal=<name>` names an
auxiliary normal-map graph. Existing `material <id> type=graph texture=<id>` is
GCS-5 and unchanged. See `BACKEND-INTERFACE.md`, `OPENKTG-OPS.md`,
`openktg-ops.json`, `RESOURCE-BUDGETS.md`, `SCENE-FORMAT.md` and
`MATERIAL-FORMAT.md`.

## Demonstrated materials

- `vent-grille` — transformed/repeated glyph bars, noise and baked relief.
- `vent-grille-normal` — auxiliary normal-map data from the grille height.
- `weathered-metal` — noise/cells, distort, blur and colour grading.
- `bulkhead` — glow-rect panel plates, glyph overlay, normal/bump relief.
- `industrial-floor` — beveled glow-rect floor plates, noise and colour grade.
- `control-surface` — illuminated amber control panels from cells and glow rects.

Applied in `scene-openktg.gcs` (one room) and `scene-openktg-multiroom.gcs`
(two rooms with the same grille material for world-scale comparison). Stage
images are in `evidence/openktg-stages/`; flat textures in
`evidence/openktg-textures/`.

## Tests

`make test` covers the GCS-1..GCS-5 regressions plus OpenKTG valid generation,
deterministic repeat, cache sharing, pixel conversion, normal-map output,
invalid backend/operation/params/refs/cycles, budget exhaustion, failed cleanup,
GCS-4/GCS-5 hash preservation, 1,000 updates, loader stability and frozen S1.
ASAN/UBSAN evidence is in `evidence/asan.txt`.

## Post-freeze acceptance

`NO-CODE-FREEZE.txt` records the executable, host, adapter, OpenKTG sources,
Glon source, glyph-bearing host hash and build. After freeze,
`scene-openktg-accept.gcs` loaded with the unchanged executable: `OKTG PASSED`,
wall hash `16779fc2`, normal hash `d1d587ef`, scene/save-reload passed and frozen
hashes were identical. See `evidence/nocode.txt` and `evidence/openktg-accept/`.

## Scope and caveats

Actual normal-mapped shader lighting is not implemented; OpenKTG normal maps are
generated and retained as data while display surfaces use baked bump lighting.
No GPU shader/PBR/deferred pipeline, animation, external fonts, bitmap imports,
per-frame generation, new Glon syntax or frozen-S1 changes. Windows execution was
not attempted. No push, merge, tag or release.
