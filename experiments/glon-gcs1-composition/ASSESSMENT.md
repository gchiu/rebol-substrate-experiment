# GCS-1 assessment

## Result

Implemented and verified: a saveable/reloadable raylib 3D medical bay with
Glon-controlled doors, a wall switch, a linked light and an unlinked light.
The switch-to-light connection is data (`link switch 0 light 0`), not a C
special case.

- Door behaviour remains independent of switch/light.
- Seven independent door instances remain available.
- Switch/light state is read from Glon; C only supplies native input and
  renders.
- No C state machines, no stdout state protocol, no per-frame source parsing,
  no duplicate Glon source per instance.
- No interpreter/S1 changes; frozen S1 unchanged.

## Tests

`--test` passes all door, switch, light, composition, persistence and runtime
checks. See `evidence/test.txt`:

- closed-door blocking, open-door passage, proximity and obstruction reversal;
- seven-door independence;
- switch on/off; linked light follows; unlinked light stays off;
- switch/door independence;
- multiple events before one tick;
- invalid door ID, invalid mask, invalid switch ID;
- save/reload into a fresh session; initial state and composition preserved;
- malformed config rejected;
- 1,000 updates: loader 43,252 → 43,252; no HALT.

## Performance

Same WSLg/raylib 5.5/OpenGL 4.2 environment. Five alternating 7-door runs
against archived structured ABI `4f85a05`; three 1-door runs. Medians:

| Mode | ABI avg / p95 / Glon | GCS avg / p95 / Glon | GCS draw | Loader |
|---|---|---|---|---|
| 1 door | 9.826 / 15.449 / 0.285 ms | 10.095 / 15.493 / 0.482 ms | 9.611 ms | 43,252 |
| 7 doors | 11.896 / 17.672 / 1.628 ms | 11.921 / 17.441 / 1.468 ms | 10.451 ms | 43,252 |

- Frame differences are within host-load noise. **No speed improvement is
  claimed.**
- GCS event processing is small: median ~0.0015 ms/frame (one) and
  ~0.0098 ms (seven); status ~0.106/~0.096 ms; tick ~0.373/~1.362 ms.
- The GCS scene adds switch/light state; loader is **+544 cells** over the
  archived ABI.
- Not comparable with G6N.2 (different renderer/scene/method).

## Limitations

- Fixed capacity: 7 doors, 2 switches, 2 lights; no dynamic creation.
- Only door/switch/light types; no lights with arbitrary parameters, elevators
  or actors.
- G1A event wrapper parses on transitions, not per frame.
- No audio, Windows build or physical acceptance.
- Basic procedural visuals; not a production asset pipeline.
- G6N.3 remains documented but unimplemented.

## Next decisions

- Batched typed component commands and a typed state schema.
- Dynamic instance registration within a fixed arena.
- General connection graph beyond switch→light.
- Production collision/navigation and asset systems.
- Windows raylib host and physical review.
