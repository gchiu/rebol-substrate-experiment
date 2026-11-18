# Glon + raylib component ABI assessment

## Result

The component ABI is implemented and verified. One reusable Glon door
definition controls seven independent 3D doors. Behavioural state remains in
Glon; the host only supplies native inputs and consumes structured state.

- Deterministic tests: PASS (`evidence/component-test.txt`).
- Independent instances: PASS.
- Event ordering and invalid ID/mask handling: PASS.
- Closed-door collision, open passage, delayed close, obstruction reversal:
  PASS.
- 1,000 repeated updates: loader stable at **42,708** cells; no HALT.
- No C door state machine.
- No duplicated Glon source per door.
- No application-state stdout capture.
- No per-frame source parsing.

## Interface

Input uses the existing G1A live event path (`in<id>-<mask>`, edge-triggered).
State uses the existing `r0_s1_run_persistent` + `r0_s1_result` APIs through a
pre-parsed `values` block. See `HOST-ABI.md` and `COMPONENT-ABI.md`.

This is a supported-runtime mechanism, not an interpreter change. The only
costly path is the existing G1A event wrapper, which runs only on an input
transition and restores the loader high-water mark. Tick and status blocks are
pre-parsed.

## POC vs component ABI

Same scene, raylib 5.5, WSLg D3D12, 1280×720, 600 frames, alternating runs.
Medians of five runs:

| Mode | POC avg | ABI avg | POC p95 | ABI p95 | POC Glon | ABI Glon |
|---|---:|---:|---:|---:|---:|---:|
| 1 door | 10.907 ms | 10.222 ms | 16.842 ms | 15.998 ms | 0.193 ms | 0.235 ms |
| 7 doors | 12.161 ms | 11.993 ms | 17.847 ms | 17.766 ms | 1.127 ms | 1.310 ms |

The frame differences are within host-load noise; this does **not** demonstrate
that the ABI is faster. Glon update time is slightly higher because of the
event/state boundary. Communication overhead is small: median event time
**0.0018 ms/frame** for one door and **0.0102 ms/frame** for seven; status read
is **0.0176 / 0.0802 ms**. Tick time is **0.216 / 1.220 ms**.

Loader: POC **42,435**; ABI **42,708** (+273). No loader growth across 1,000
updates. Managed-heap allocation was not separately instrumented.

Native render time (representative run): **9.96 ms** one-door, **10.48 ms**
seven-door. These are raylib draw/EndDrawing measurements, not a separate GPU
timer.

These numbers are not comparable with G6N.2: different renderer, scene,
resolution/workload, host and method.

## Suitability for the Game Construction Set

Appropriate direction, with a production interface change:

- Keep Glon as the behaviour/execution substrate.
- Keep established libraries for graphics/collision/navigation/audio.
- Keep component identity, input masks, deterministic tick order and structured
  state separate from rendering.
- Replace the POC's one-event-per-instance and `values` result walk with a
  batched input command and typed state schema when scaling beyond seven.
- Keep the G1A event boundary for transition-driven input only; do not turn it
  into per-frame parsing.
- Use an established collision/navigation library in the future host.

No audio, Alien, LOS, full ship or production GPU architecture was added.
G6N.3 remains documented but unimplemented.

## Known limitations

- Seven fixed slots; no dynamic create/destroy.
- Only the door component type is implemented.
- Event dispatch uses the existing G1A live wrapper per input transition.
- Performance is not improved; it is roughly equivalent in frame time and
  slightly slower in Glon update time.
- No Windows build.
