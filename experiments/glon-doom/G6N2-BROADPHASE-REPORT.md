# G6N.2 — Door collision/LOS broadphase

## What changed

G6N.2 adds a **conservative global door-field broadphase** before the existing
exact door narrowphase.

- The host derives a static union AABB from the canonical `g6n_doors[]` table:
  `x=736..2176`, `y=192..448` at the 32-unit radius pad.
- `doom/check-forward` rejects every door when the collision query lies outside
  that union.
- `doom/los-forward` rejects every door when the LOS segment's AABB lies
  entirely outside that union.
- Accepted queries still run the unchanged narrowphase:
  - `doom/check-door`: `door-leaf` plus the two exact leaf `seg` tests.
  - `doom/los-door`: `door-leaf` plus the two exact leaf `los-seg` tests.
- Fully open, partially open and closed leaves are all covered because every
  leaf remains inside its portal span; the broadphase does not approximate or
  replace leaf geometry.
- `g6n_door_broadphase` defaults on. `--g6n-no-door-broadphase` disables it for
  comparison. The older controller-only `g6n_broadphase` candidate remains
  separate and default-off.
- No change to Glon semantics, player/Alien speed, ship layout, door state,
  obstruction reversal or audio.

### Limitation found during evaluation

The union is deliberately coarse. It removes unrelated queries outside the
door field, but the central corridor lies inside the union because all seven
portals are in that field. In the corridor the broadphase cannot reject the
four side doors on a centre-line walk. The remaining cost is therefore the
per-door exact narrowphase. A per-door or group AABB index is the next step,
but was **not** implemented here because the instruction was to report the
remaining bottleneck before further changes.

## Verification

`tests/compare_g6n2_broadphase.py` runs the deterministic G6N door probes twice,
with broadphase on and off, and compares the complete probe stream.

- Broadphase on: PASS.
- Broadphase off: PASS.
- Probe streams identical: **yes**.
- Cases include closed/partial/open bridge leaves, door centre and leaf
  collision, centre/leaf LOS, player and Alien triggers, engineering door,
  side-door independence and repeated cycles.
- Evidence:
  - `evidence/g6n2/verification.txt`
  - `evidence/g6n2/door-probes-on.txt`
  - `evidence/g6n2/door-probes-off.txt`

Full `make test` passed, including G6N/G6N.1, self-test, G6M/G6L traversal,
audio and frozen-S1.

## Performance

Linux WSLg D3D12, 960×600, 180-frame GL bench; 5-repeat medians for headless.
The native Windows G6M/G6N comparison remains authoritative.

### Headless — 100 forward ticks from `(1300,320)`

| Mode | Tick ms | Distance | Units/s |
|---|---:|---:|---:|
| G6M-equivalent | 9.402 | 800 | 471.4 |
| G6N.2 broadphase on | 22.522 | 800 | 216.4 |
| G6N.2 broadphase off | 22.269 | 800 | 219.0 |
| G6N no door collision/LOS | 14.722 | 800 | 356.8 |

The headless corridor walk starts inside the union, so the global broadphase
does not reject the side doors and correctness-preserving tick time is
unchanged. Movement remains exactly 800 units; no speed change.

### GL — 180 frames

| Mode | Sim ms | Submit ms | Total ms | FPS |
|---|---:|---:|---:|---:|
| G6M-equivalent | 48.69 | 2.54 | 59.14 | 16.9 |
| G6N.2 broadphase on | 80.95 | 2.47 | 90.73 | 11.0 |
| G6N.2 broadphase off | 94.67 | 2.64 | 104.92 | 9.5 |
| G6N no door collision/LOS | 52.55 | 2.39 | 61.92 | 16.1 |

Broadphase on reduces GL frame time from **104.92 ms to 90.73 ms**
(**13.5%**, **9.5 → 11.0 FPS**) by rejecting queries outside the door field.
It does **not** reach the G6M-equivalent **16.9 FPS**. The measured remaining
bottleneck is the exact per-door leaf narrowphase in the central corridor.

## Reproduction

```sh
cd experiments/glon-doom
make
make broadphase-test
./build/doom --g6n-door-test
./build/doom --g6n-door-test --g6n-no-door-broadphase
./build/doom --g6n-perf-test --auto-doors
./build/doom --g6n-perf-test --auto-doors --g6n-no-door-broadphase
```

### Measurement variability

The archived primary run is the uncontended 5-repeat run quoted above
(90.73 ms on / 104.92 ms off, G6M-equivalent 59.14 ms). A later rerun while
another workspace process loaded the same host measured 175.20 ms on /
206.04 ms off (G6M-equivalent 123.11 ms). Probe equivalence, query results and
the 800-unit movement distance were unchanged. Use same-host comparisons rather
than absolute times; both runs are retained under
`evidence/g6n2/verification.txt` and `evidence/g6n2/verification-under-load.txt`.
