# G6N.3 — stopped checkpoint and handover

Date: 2026-11-18

Decision: **stop bespoke 3D-engine development.** Glon should use established
rendering, collision, audio and asset-loading libraries through a small, stable
host interface. Evaluate the library and design that interface separately.

The current tree is left at the stable **G6N.2** checkpoint. G6N.3 has not been
implemented. This checkpoint is archived in one ordinary commit on
`glon-avp-g6m-forward`; nothing was pushed, merged, tagged or released.

## Implemented

- G6L station repair and traversal.
- G6M forward deck: five rooms, central corridor, bridge, construction recipes,
  two-sided wall skins.
- G6N seven shared automatic doors, canonical C door table, controller,
  signage, collision/LOS leaves, audio.
- G6N.1 directional side-door activation and separate opening/closing hiss.
- G6N.2 conservative **global union AABB** broadphase before the exact door
  narrowphase:
  - union `x=736..2176`, `y=192..448` with 32-unit radius pad;
  - enabled by default; `--g6n-no-door-broadphase` disables it;
  - exact leaf collision/LOS narrowphase retained;
  - deterministic broadphase on/off probe streams identical;
  - performance harness and `make broadphase-test`.
- G6N.2 Windows build and launcher:
  - `dist/g6n2/windows/doom.exe`
  - 8,309,248 bytes
  - SHA-256 `e81ed0a7c8f2631eeee2605a0ae53ed21c1306e1c8df36b6bd956dca165dd664`
  - `run-g6n2.bat`

## Proposed but not implemented

- G6N.3 expanded 3 km-scale forward section.
- Per-door collision AABB rejection.
- Per-door LOS segment AABB rejection.
- Broadphase/narrowphase rejection counters and query counters.
- Automated clear-lane corridor clearance test.
- Expanded room furniture, navigation, connectivity and screenshots.
- Extended-corridor walkthrough capture.
- G6N.3 Windows executable and launcher.
- 95th-percentile frame-time reporting.

The preserved design is in `G6N3-EXPANDED-SHIP-DESIGN.md`. It is a design target,
not applied geometry.

## Current measured state

Linux WSLg D3D12, 960×600, 180-frame GL bench; latest `make broadphase-test`:

| Mode | Headless tick ms | Units/s | GL total ms | FPS |
|---|---:|---:|---:|---:|
| G6M-equivalent | 9.402 | 471.4 | 59.14 | 16.9 |
| G6N.2 broadphase on | 22.522 | 216.4 | 90.73 | 11.0 |
| G6N.2 broadphase off | 22.269 | 219.0 | 104.92 | 9.5 |
| G6N no door collision/LOS | 14.722 | 356.8 | 61.92 | 16.1 |

- Movement distance remains exactly **800** units per 100 forward ticks in all
  modes; movement speed was not changed.

Performance numbers are host-load sensitive. The primary archived run is
90.73 ms on / 104.92 ms off / 59.14 ms G6M-equivalent; a later contended rerun
measured 175.20 / 206.04 / 123.11 ms with identical probe results. See both
files under `evidence/g6n2/`.

- The global union improves GL frame time by **13.5%**, but does not approach
  the G6M baseline.
- Headless corridor walk is effectively unchanged because the walk lies inside
  the union.
- The remaining bottleneck is the exact per-door leaf narrowphase in the
  central corridor: two leaf segments for collision and two for LOS per door.

Evidence:

- `evidence/g6n2/verification.txt`
- `evidence/g6n2/door-probes-on.txt`
- `evidence/g6n2/door-probes-off.txt`
- `G6N2-BROADPHASE-REPORT.md`
- `G6M-G6N-PERFORMANCE-INVESTIGATION.md`

## Tests last passed

- Full `make test`.
- `--g6n-door-test` with broadphase on and off; probe streams identical.
- `--g6n-orientation-test`.
- `--g6n-audio-test`.
- `--self-test`.
- `--g6m-traversal-test`, `--g6l-traversal-test`.
- `./check-frozen-s1.sh` (S1 `f90496c26dc45c7a387d8fc8639cd2781507d3d2`).

## Architectural findings

1. Door collision/LOS checks, not rendering or audio, dominated the G6N
   regression.
2. A coarse global union is not sufficient for an expanded ship: the central
   corridor contains all seven portals by construction.
3. Per-door/group rejection attempts placed inside the recursive Glon
   `check-door`/`los-door` path ran into the current loader/VM limits
   (`loader_exhausted` or a machine HALT). Those prototypes were **not retained**.
   The hot-loop spatial index belongs in the host/library collision layer, not in
   the 64K Glon recursion path.
4. The canonical door table already centralises door geometry, but room bounds,
   furniture and static collision still live across Glon and the host. The
   future host should own one layout table and derive those representations.
5. The existing 64K memory map and frozen S1 must remain untouched. Raising
   loader capacity is a separate scaling experiment, not a fix.

## Preserved references

- `dist/g6m/windows/doom.exe` — `eb1039bd...`
- `dist/g6n/windows/doom.exe` — `668c2525...`
- `dist/g6n1/windows/doom.exe` — `6e60d282...`
- `dist/g6n2/windows/doom.exe` — `e81ed0a7...`

No reference binary was overwritten.
