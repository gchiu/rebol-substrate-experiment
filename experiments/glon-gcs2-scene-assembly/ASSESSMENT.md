# GCS-2 assessment

## Result

**Complete.** Three scenes run through the same executable and the same
`host-components.glon` source:

1. medical bay (7 logical doors, 2 switches, 2 lights, 6 beds);
2. control room (1 door, 2 switches, 2 lights, two independent links);
3. third scene created **after executable/source freeze** using only
   `scene-third-acceptance.gcs` (1 door, 1 switch, 1 light).

The third scene ran with the unchanged executable and Glon source; SHA-256
hashes before/after matched.

## Capability baseline

Before GCS-2, room dimensions, wall/door geometry, switch positions, light
positions, beds, collision and door/corridor layout were hardcoded in the C
host. GCS-1 only data-defined component IDs, initial states and links. GCS-2
moves room dimensions, placements, geometry derivation, collision and host
object associations into `scene.gcs`.

## Verification

`make test` passes:

- Medical GCS-1 behaviour: doors, seven independent states, switch/lights,
  save/reload, 1,000 updates.
- Control room: two independent switch→light links; unrelated light unaffected;
  door proximity/open; save/reload; 1,000 updates.
- Third scene: same generic scene test; save/reload; 1,000 updates.
- Negative loader tests: duplicate component, invalid link, out-of-range
  position, unsupported primitive, malformed line.
- Loader stable at **43,316** cells; no HALT; frozen S1 passes.

## Performance

Same environment, master scene comparisons with GCS-1 `f8dbeef`; medians of five
alternating runs for medical and five runs each for control/third.

| Scene | Avg | p95 | Glon | Draw | Scene load | Loader |
|---|---:|---:|---:|---:|---:|---:|
| Medical GCS-1 | 11.895 ms | 19.773 ms | 1.516 ms | 10.494 ms | — | 43,252 |
| Medical GCS-2 | 12.138 ms | 18.609 ms | 1.899 ms | 10.237 ms | 25.621 ms | 43,316 |
| Control | 10.009 ms | 16.589 ms | 0.599 ms | 9.418 ms | 22.475 ms | 43,316 |
| Third | 9.329 ms | 13.625 ms | 0.594 ms | 8.741 ms | 21.369 ms | 43,316 |

Scene differences are partly geometry/workload; frame differences are within
host-load noise. **No performance improvement is claimed.** Medical Glon is
slightly higher (+0.383 ms) and loader +64 cells due to scene/count support.
Event processing is ~0.015 ms/frame medical and ~0.002 ms control/third.

## No-code acceptance

- Frozen executable: `dfbdfcdb...`
- Frozen `host-components.glon`: `7f9c5db2...`
- Frozen `glon_raylib_host.c`: `16ae51aa...`
- Post-freeze config: `scene-third-acceptance.gcs`
- Test result: PASS; hashes unchanged.

## Limitations / next decisions

- Door 0 must be on the back wall; other walls/rotations and multi-room topology
  are deferred.
- Fixed 7/2/2/6 capacity; no dynamic creation.
- Only doors/switches/lights/beds; no elevators/actors/audio.
- Basic native collision, no production navigation library.
- Scene loader is host C, not a general editor/script language.
- Windows build and physical acceptance remain pending.
- Next: typed/batched component ABI, dynamic registration in a fixed arena,
  general room/portal graph, asset primitives, production collision/navigation.
