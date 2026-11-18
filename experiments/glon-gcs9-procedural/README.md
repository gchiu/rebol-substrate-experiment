# GCS-9 — procedural world construction

Phase A only. No host ingestion, renderer optimisation or component-state
scaling is implemented.

Base: accepted GCS-7 documentation commit `4f656ed`.
Implementation commit: `ecd4c06`. No GCS-7 asset or behaviour was changed.

## What is implemented

- Loadable `world.glon` construction vocabulary.
- One high-level command, `world/build-grid rows cols seed`.
- A generic flat descriptor with rooms, connections, component placements and
  spawn, independent of the grid recipe.
- Deterministic bounded LCG variation and material-palette selection.
- A Phase A verifier that checks counts, IDs, references, reachability,
  reproducibility and variation for 1, 10 and 100 rooms.

## Commands

```sh
cd experiments/glon-gcs9-procedural
make test
```

The verifier loads `jupyter/prelude.glon` and `world.glon`, then runs the same
command with `1 1 42`, `2 5 42` and `10 10 42`.

## Verified Phase A results

Configuration: Linux/WSL, 64K reference map, default managed heap
`[32768,40000)`, loader heap `[40000,54800)`, `-O2`.

| Case | Rooms | Connections | Components | Descriptor cells |
|---|---:|---:|---:|---:|
| 1×1 | 1 | 0 | 1 | 27 |
| 2×5 | 10 | 13 | 10 | 262 |
| 10×10 | 100 | 180 | 100 | 2,871 |

- `world.glon`: 7,581 bytes.
- Loader after prelude: 41,228 cells; after `world.glon`: 42,482 cells;
  after parsing the largest command block: 42,598 cells. Construction does not
  grow the loader.
- 100-room managed heap high: 37,312 cells (before construction: 34,416).
  Headroom to the managed-heap limit is 2,688 cells.
- 100-room construction: 120.219 ms in the recorded evidence run; three
  repeated runs were 125.258, 123.126 and 124.677 ms (median 124.677 ms).
  GC count 2.
- Same-seed hashes match; different seeds differ:
  - 1 room: `effa201b2a8c37e1`, seed+1 `d86a413d29503a41`
  - 10 rooms: `43a5e94c10692c3b`, seed+1 `e26dd321eba1d88b`
  - 100 rooms: `250146968fdd80f1`, seed+1 `0774e29757b74121`
- After the verifier copies/hashes the descriptor, explicit collection reclaims
  3,904 cells for the 100-room case. Reclamation is therefore possible after
  host ingestion; no persistent global retains the construction block.
- Reachability, unique IDs, valid references, positive dimensions and portal
  widths pass for all three cases.

Evidence: `evidence/phase-a-test.txt`.

## Important limitation found

The first per-room recursive implementation exhausted the return stack at 100
rooms (`RP` guard at 16,412 cells), even though managed heap allocation fit.
The fixed generator batches ten rooms per recursion frame and separates
connection iteration into row/column recursion. This is a generator change only;
no frozen S1, parser, evaluator, GC or memory-map change was made.

## Not implemented

- Host descriptor ingestion and dynamic host arrays (Phase B).
- Rendering or navigation of the generated world (Phase B).
- Dynamic door/switch/light state scaling (Phase C).
- Renderer culling/optimisation (deferred until a Phase B baseline).
- 180 dynamic doors; Phase A connections are open portals.
