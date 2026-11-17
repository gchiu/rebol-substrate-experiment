# G6N.1 — door proximity and audio corrections

Status: **EXPERIMENTAL; Linux tests and Windows cross-build complete; native
Windows visual/gameplay acceptance pending.** No push, merge, tag or release.

- Branch: `glon-avp-g6m-forward` (existing G6N working branch)
- Baseline: uncommitted G6N seven-door architecture
- Frozen S1: `f90496c26dc45c7a387d8fc8639cd2781507d3d2` (unchanged)
- Windows exe: `dist/g6n1/windows/doom.exe`, 8,303,616 bytes
- SHA-256: `6e60d2820c40c359496c16a9f61515a575a4a249498ab1d416ffd460703c07a9`
- Launcher: `dist/g6n1/windows/run-g6n1.bat`

## 1. Corridor pass-by correction

G6N used one circular proximity radius for every door. The side-room doors sit
on the corridor walls at `y=224` and `y=416`; a player walking the centre lane
`y=320` was within 96 units of both rows and opened every side door.

G6N.1 keeps the shared controller but gives each door a configurable
activation shape:

- axis-0 doors (`ENGINEERING`, `MAIN ACCESS`, `BRIDGE`) keep the circular
  `proximity` radius used for approach along the corridor;
- axis-1 room doors use a rectangle with:
  - `side=-1` for the room on the negative side (`COMMS`, `CREW QUARTERS`);
  - `side=+1` for the room on the positive side (`MED BAY`,
    `ENGINEERING CONTROL`);
  - `corridor_depth=72` — deliberate approach distance into the corridor;
  - `room_depth=420` — full room-side activation from inside the room;
  - `edge=8` — lateral margin beyond the clear opening.

The central corridor is 192 wide. The 72-unit approach depths leave the centre
pass-by lane `y≈296..344` untriggered. A player who steps toward a doorway
still enters the zone naturally. The same zone is used for the living main
Alien. Scuttlers still do not trigger doors.

No room or ship geometry was moved. The only geometry-related change is the
door configuration data and the controller's zone test.

## 2. Opening-hiss correction

Trace:

1. Glon controller updates each door's `open`/`target`.
2. Host derives `CLOSED/OPENING/OPEN/CLOSING` from the packed `open,target`
   status.
3. `sfx_auto_door_event` emits exactly one event on a state transition:
   `OPENING` → door-open, `CLOSING` → door-close; `OPEN`/`CLOSED` emit none.
4. The host audio backend loads `door_open.wav` (97,020 mono frames, 2.2 s)
   and `door_close.wav` (52,920 frames, 1.2 s).

The missing hiss was caused by opening and closing sharing one per-door voice
tag: starting the closing sound stopped the still-playing opening sound. G6N.1
now uses separate tags (`100+i` open, `200+i` close), so a close transition
does not erase the opening hiss. Reopening stops the pending close tag before
starting the new open sound. The voice pool is 16, enough for all seven doors
to have independent open/close events.

The opening gain is also raised from 1.00 to 1.35; the source peak remains
within S16 with the existing master clamp. Dispatch is still transition-based,
not per-frame, so proximity updates cannot retrigger or overlap sounds.

## 3. Tests and actual results

Full `make test` passed with exit 0, including:

- `--g6n-door-test`: **PASSED**
- `--g6n-orientation-test`: **PASSED**
- `--g6n-audio-test`: **PASSED**
- `--gl-g6n-shots`: 17 captures
- retained self-test, G6L/G6M tests, gameplay/navigation, combat, cocoon,
  audio/SFX/E2E and frozen-S1 checks.

New door coverage:

- corridor pass-by leaves COMMS, CREW QUARTERS, MED BAY and ENGINEERING
  CONTROL closed;
- intentional approach opens only the approached side door;
- entry from inside the room keeps it open; exit closes it after delay;
- main Alien triggers a side-room door;
- independent side doors remain closed;
- bridge player/Alien/obstruction/reversal/repeated-cycle tests remain.

New audio coverage:

- door open and close assets load;
- exactly one open event per opening transition;
- exactly one close event per closing transition;
- closing→opening reversal emits exactly one opening event;
- opening voice remains active when the closing voice starts;
- the shared host audio path dispatches both voices.

## 4. Loader

- Auto doors off: after game `22,121/25,000` used (`2,879` free); after host
  blocks `23,442/25,000` used (`1,558` free).
- Auto doors on: after host blocks `23,974/25,000` used (`1,026` free).
- The optional controller costs about 532 cells when loaded. No 512-form
  limit failure; the previous G6N loader-table pressure remains controlled by
  the flat config, optional controller file and compact test-scene helpers.

## 5. Files changed

- `experiments/glon-doom/doom-host.c` — directional door config, zone
  injection, audio tags/gain/voice pool, transition dispatch, G6N.1 tests.
- `experiments/glon-doom/g6n-auto.glon` — `door-in-zone` / directional
  `door-near?`, preserved controller.
- `experiments/glon-doom/doom.glon` — config stride 11; shared state/collision
  paths unchanged.
- `experiments/glon-doom/Makefile` — `--g6n-audio-test`.
- `experiments/glon-doom/G6M-CONSTRUCTION-RECIPES.md` — directional fields,
  zone rule and audio-tag rule.
- `experiments/glon-doom/README.md` — G6N.1 note.
- `experiments/glon-doom/run-g6n1.bat`, `README-G6N1.txt`,
  `build-g6n1-windows.sh`.
- `experiments/glon-doom/evidence/g6n1/*` — zone diagram, test logs.
- `experiments/glon-doom/G6N1-DOOR-PROXIMITY-AUDIO-REPORT.md`.
- `GLON-ARCHITECTURE-MEMORY.md`, `MEMORY.md` — measurements and decisions.

## 6. Visual evidence

- `experiments/glon-doom/evidence/g6n1/door-activation-zones.png`
- `experiments/glon-doom/evidence/g6n1/door-test.txt`
- `experiments/glon-doom/evidence/g6n1/audio-test.txt`
- `experiments/glon-doom/evidence/g6n1/orientation-test.txt`
- `experiments/glon-doom/evidence/g6n1/tests.txt`
- `experiments/glon-doom/evidence/g6n1/tests-full.txt`
- Door appearance and signage captures remain under
  `experiments/glon-doom/evidence/g6n/`; geometry is unchanged.
- Packaged under `dist/g6n1/evidence/`.

## 7. Known limitations

- Native Windows visual/gameplay acceptance remains mandatory.
- Opening and closing use separate voices; on a close that begins while the
  2.2 s opening hiss is still playing, the short tails can overlap.
- Door 0 retains legacy aliases and its manual E path in automatic-disabled
  test mode.
- Hatchling confinement remains an engineering-room flag; test scenes clear it.
- The CPU renderer still only shows the legacy corridor door.

## 8. Unresolved decisions

- Whether to shorten/split the opening asset or increase the closing delay to
  eliminate the brief open/close tail overlap.
- Whether the automatic controller stays in `g6n-auto.glon` or returns to
  `doom.glon` if loader capacity is increased.
- Native Windows acceptance remains the final gate.
