# G6M vs G6N — movement slowdown investigation

Status: **MEASURED CAUSE REPORTED; NO FIX APPLIED.** Uncommitted investigation
only. Native Windows G6M/G6N reference binaries were not overwritten.

- Branch: `glon-avp-g6m-forward`
- Native baseline: G6M (reported faster by native Windows testing)
- Current tree: G6N plus G6N.1 (directional doors and audio fix)
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Platform for decomposition: Linux WSLg D3D12, AMD Radeon(TM) Graphics,
  960×600 GL bench, 180 frames. The native comparison remains authoritative.

## 1. Method

G6M source is uncommitted on the same branch, so the Linux decomposition uses a
G6M-equivalent configuration of the current tree:

- automatic controller off;
- G6N door collision and LOS off;
- G6N door rendering off;
- G6N new-door audio dispatch off;
- G6N two-sided G6M wall skins off.

Each G6N subsystem was then re-enabled independently. The measurements are
relative subsystem isolation, not a claim that the native Windows frame times
equal these Linux numbers.

Commands used:

```
./build/doom --g6n-perf-test <flags>
./build/doom --gl-bench 180 960 600 <flags>
python3 tests/measure_g6m_g6n_perf.py
```

The reproducible matrix is in
`experiments/glon-doom/evidence/g6m-g6n/performance.txt`.

## 2. Headless simulation/movement measurements

300 stationary ticks; 500 door-controller updates where enabled; 100 forward
ticks from `(1300,320)` in the central corridor. Distance is `800` in every
mode, confirming the per-tick movement speed was not changed.

| Mode | Controller ms | Tick ms | Audio ms | Walk ms | Distance | Units/s |
|---|---:|---:|---:|---:|---:|---:|
| G6M-equivalent | 0.000 | 9.995 | 0.0001 | 1761.4 | 800 | 454.2 |
| G6N full | 4.051 | 22.451 | 0.0001 | 3650.8 | 800 | 219.2 |
| G6N no controller | 0.000 | 19.067 | 0.0000 | 3287.4 | 800 | 243.3 |
| G6N no collision/LOS | 4.121 | 14.052 | 0.0000 | 2209.2 | 800 | 362.1 |
| G6N no collision check | 4.119 | 14.204 | 0.0000 | 2771.5 | 800 | 288.7 |
| G6N no LOS | 4.101 | 22.821 | 0.0000 | 3032.2 | 800 | 263.9 |
| G6N no new-door audio | 4.061 | 22.911 | 0.0000 | 3603.8 | 800 | 222.0 |
| G6N no door render | 4.068 | 22.841 | 0.0001 | 3641.0 | 800 | 219.8 |
| G6N single-sided walls | 4.098 | 22.997 | 0.0000 | 3571.5 | 800 | 224.1 |

## 3. GL frame-time measurements

180 frames at 960×600, identical scene/camera input and tick masks:

| Mode | Sim ms | Submit ms | Total ms | FPS |
|---|---:|---:|---:|---:|
| G6M-equivalent | 54.82 | 2.77 | 63.80 | 15.7 |
| G6N full | 110.09 | 3.17 | 119.87 | 8.3 |
| G6N no collision/LOS | 61.34 | 3.16 | 71.12 | 14.1 |
| G6N no collision check | 82.03 | 3.24 | 91.87 | 10.9 |
| G6N no LOS | 85.17 | 3.08 | 94.69 | 10.6 |
| G6N no controller | 104.42 | 3.13 | 113.87 | 8.8 |
| G6N no new-door audio | 107.51 | 3.10 | 117.08 | 8.5 |
| G6N no door render | 107.21 | 2.91 | 116.49 | 8.6 |
| G6N single-sided walls | 106.60 | 3.12 | 116.40 | 8.6 |

## 4. Measured cause

**The dominant regression is the G6N door collision and line-of-sight checks,
not the proximity controller, rendering or audio.**

- Disabling both door collision and LOS moves the GL frame time from
  `119.87 ms` to `71.12 ms` and FPS from `8.3` to `14.1`, close to the
  G6M-equivalent `15.7 FPS / 63.80 ms`.
- Disabling collision alone recovers about `28 ms/frame` (`8.3 → 10.9 FPS`).
- Disabling LOS alone recovers about `25 ms/frame` (`8.3 → 10.6 FPS`).
- The automatic controller costs about `4.05 ms` per forced controller update,
  but disabling it in the rendered bench only recovers about `6 ms/frame`
  (`8.3 → 8.8 FPS`) because it is not near every queried door on every tick.
- New-door audio dispatch measures `~0.0001 ms`; disabling it changes the GL
  average by less than `3 ms` in this run.
- Door rendering is about `3.1 ms` submit time and changes by only ~`0.3 ms`
  when disabled; two-sided wall skins are also secondary.
- Movement distance per 100 ticks stays exactly `800` in every mode. The
  slowdown is lower simulation throughput/frame rate, not a changed movement
  speed. The interactive loop's fixed-step accumulator then processes fewer
  ticks per real second, reducing actual movement distance per second.

The cost path is:

`doom/check-forward` → `doom/check-doors` → `doom/check-door` (7 doors) →
`doom/door-leaf` + leaf `doom/seg` calls

and

`doom/los-forward` → `doom/los-doors` → `doom/los-door` (7 doors) →
`doom/door-leaf` + leaf `doom/los-seg` calls.

These run on every relevant wall collision/LOS query, while G6M had no door
checks at the G6M portals. The result is a large increase in Glon VM work per
tick, before rendering or audio.

## 5. Instrumentation added (not a fix)

- `--g6n-perf-test` — controller/tick/audio/corridor-walk measurement.
- `--auto-doors` / `--manual-doors`.
- `--g6n-disable-door-check` / `--g6n-disable-door-los` /
  `--g6n-disable-door-collision`.
- `--g6n-disable-door-render`.
- `--g6n-disable-door-audio`.
- `--g6n-single-sided-walls`.
- `--g6n-simple-proximity` (G6N-style circular zone comparison).
- `--g6n-broadphase` (candidate skip; **not enabled in normal gameplay**).
- `tests/measure_g6m_g6n_perf.py`.

Normal gameplay defaults remain G6N.1: collision, LOS, controller, rendering
and audio are enabled; broadphase is off. No movement speed, map, room or
frozen-S1 semantics were changed. No fix has been implemented.

## 6. Verification

- `--g6n-door-test`: PASSED
- `--g6n-orientation-test`: PASSED
- `--g6n-audio-test`: PASSED
- `--self-test`: PASSED
- `--g6m-traversal-test`: PASSED
- `--g6l-traversal-test`: PASSED
- `check-frozen-s1.sh`: PASSED

Reference binaries under `dist/g6m`, `dist/g6n` and `dist/g6n1` were not
overwritten. No Windows build was made in this investigation.

## 7. Next correction target

The measured target is the **per-door collision/LOS hot path**. The next change
should reduce repeated door-leaf computation and/or avoid scanning all seven
doors when no door is relevant, while preserving the seven-door state,
directional activation, leaf-span consistency, audio and Alien/hatchling
behaviour. That correction is intentionally **not** part of this report.

> **G6N.2 follow-up:** a conservative global door-field broadphase was added
> and evaluated. See `G6N2-BROADPHASE-REPORT.md`. It preserves exact results and
> cuts the GL frame time by about 13.5%, but the central corridor remains inside
> the union; the remaining bottleneck is the per-door leaf narrowphase.
