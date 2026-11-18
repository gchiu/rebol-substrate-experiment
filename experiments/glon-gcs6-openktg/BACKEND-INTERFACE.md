# GCS-6 material backend interface

```text
GCS scene record
      |
material type=graph / fixed family / type=openktg
      |
material_validate + per-backend validator
      |
  +---+-----------------------------+
  |                                 |
GCS-5 graph cache                 OpenKTG cache
(8-bit RGBA, own operators)       (16-bit RGBA internal -> RGBA8)
  |                                 |
  +---------------+-----------------+
                  |
           raylib Texture2D
                  |
           existing textured quads
```

## Selection

- `material <id> type=brushed-metal|floor-plate|control-panel ...` — GCS-4.
- `material <id> type=graph texture=<id>` — GCS-5, unchanged.
- `material <id> type=openktg graph=<name> [normal=<name>] repeat=<m>` — GCS-6.
- `material <id> backend=openktg graph=<name> [normal=<name>] repeat=<m>` is an
  accepted explicit-backend alias.

The parser canonicalises both OpenKTG forms to `MAT_OKTG`. Unknown backend
names are rejected. A material cannot name a graph from another backend.

## Ownership boundary

Glon continues to own door/switch/light state, events, timing, obstruction and
links. The native host owns backend choice, recipe validation, graph liveness
and budgets, OpenKTG evaluation, 16→8-bit conversion, cache identity, texture
upload, UV/repeat handling and cleanup. OpenKTG never runs in Glon's per-frame
interpreter.

## Validation and diagnostics

Before evaluation the adapter checks:
- backend identity/version availability;
- size, node count, ordered IDs and earlier-only references (acyclic);
- operation arity, required/optional params and ranges;
- memory budget using liveness and known scratch;
- output and graph-name identity.

Failures return a diagnostic such as `unsupported operation`, `invalid input
reference`, `invalid noise parameters`, or `live image memory budget exceeded`.
There is no silent fallback to GCS-5 or GCS-4.

## Cache identity

Separate caches are used per backend. The OpenKTG key includes:
- `openktg` identity and pinned version;
- complete graph definition (size, all nodes, parameters, seeds, colors);
- graph name is **not** semantic and is ignored for sharing.

The host's display/normal role is a material interpretation of an image, not a
different graph; an identical graph may be referenced by more than one material.
Identical graph definitions share one generated image. GCS-5 and OpenKTG caches
never share entries.

## C ABI

`oktg_adapter.h` exposes:

```c
int oktg_generate(const OktgGraph *, unsigned char *rgba, uint32_t *hash,
                  char *err, size_t errcap, int *peak_bytes, int *scratch_bytes);
int oktg_validate(const OktgGraph *, char *err, size_t errcap);
const char *oktg_backend_id(void);
const char *oktg_backend_version(void);
```

The C++ adapter owns OpenKTG's `GenTexture`/`Pixel` objects. The host never
includes OpenKTG headers or exposes C++ types to Glon. The upstream OpenKTG
source is compiled as C++ and linked with the C host.

## Texture path

Generated pixels are converted with `channel >> 8` to raylib RGBA8, uploaded
once after context creation, set to repeat wrapping, and given mipmaps plus a
trilinear filter. Surface UVs remain world-scale based on the existing
`draw_box_s` dimensions and material `repeat`; collision geometry is unchanged.
