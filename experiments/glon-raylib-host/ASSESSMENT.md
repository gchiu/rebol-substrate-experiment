# Glon + raylib architecture assessment

## Result

The POC succeeded at its narrow goal: Glon controls a visible automatic 3D door
through a stable native interface while raylib performs rendering, camera,
distance and collision work.

- Deterministic headless tests pass: initial closed, native near/far distance,
  closed-door collision, Glon opening, open-door passage, delayed close,
  obstruction reversal, seven-door independence and seven-door close-all.
- Repeated 1,000-update runs keep the loader at **42,435** cells with no HALT.
- Glon is authoritative for `open/target/timer`; C only supplies `near` and
  `blocked`, renders from `open`, and resolves collision.

## Is this suitable for the Game Construction Set?

Promising, with a different interface shape than this POC.

Positive:

- raylib is easy to build and run on WSLg/Linux; GLFW/X11/OpenGL 4.2 worked.
- Procedural 3D geometry, first-person camera and native collision/distance are
  straightforward.
- Glon state and native spatial queries separate cleanly.
- Pre-parsed blocks avoid per-frame loader growth.

Constraints found:

- The POC uses one pre-parsed block per door/input combination (28 blocks) and
  one stdout status capture per frame. That is acceptable for seven doors but
  is not a scalable general command ABI.
- Glon update cost grows roughly linearly with slot count because each door is
  a separate Glon run. In the frame benchmark, Glon was about **0.24 ms/frame
  for one door** and **1.24 ms/frame for seven doors**.
- The host should eventually expose a compact command/event queue and a
  structured state read, rather than stdout integer capture and one block per
  combination.
- Spatial indexing/collision should live in a native library or host subsystem.
  Do not put per-door broadphase recursion back into Glon.
- The POC collision is intentionally simple. A production host needs a real
  collision/navigation library and asset pipeline.

## Measurements

Environment: WSLg, D3D12 AMD Radeon, raylib 5.5 static, GLFW/X11, OpenGL 4.2,
1280×720, 600-frame scripted benchmark, one visible door vs seven.

| Mode | Avg frame | p95 frame | FPS | Glon/frame |
|---|---:|---:|---:|---:|
| 1 door | 14.17 ms | 21.02 ms | 70.6 | 0.236 ms |
| 7 doors | 16.39 ms | 24.41 ms | 61.0 | 1.239 ms |

These are medians of seven runs; host load varied materially (1-door FPS
51.3..87.2, 7-door FPS 48.1..70.5). They are POC numbers only and are not
comparable with G6N.2: different renderer, scene, resolution/workload, hardware
state and benchmark method.

## Explicit non-goals

No audio, no Alien, no LOS, no full ship, no GPU-host production architecture,
no renderer rewrite and no change to frozen S1 or the archived AVP branch.
G6N.3 remains documented but unimplemented.
