# GK-1 Game Kit demonstration

Experimental branch: `glon-game-kit-gk0`, from accepted GVA-2 `f134b45`.
The playable GVA-2 baseline remains on `gva-scuttlers-cocoons`.

## Controls

| Action | Input |
|---|---|
| Primary fire | SPACE |
| Alternative fire | Left mouse |
| Move | WASD |
| Turn | Left / Right Arrow |
| Look up/down | Up / Down Arrow |
| Aim/look | Mouse (also available) |
| Interact | E |
| Restart | R |
| Credits | C |
| Music toggle | M |
| Diagnostics | F3 |
| Exit | Esc |
| Credits scroll | Up/Down or mouse wheel while credits are open |

F is retired. Jumping is intentionally unbound so a future jump action can use
another binding without taking Space from primary fire. Arrow turning/looking is
continuous and frame-time independent. Default speeds are 110 deg/s turning and
80 deg/s looking; set `GVA_TURN_SPEED` or `GVA_LOOK_SPEED` to override them.
While an arrow key is held, mouse deltas are ignored; otherwise a small mouse
deadzone and per-frame clamp suppress touchpad drift and recenter spikes.

## GK-1 additions

- Health pack restores 25, capped at 100; consumed once.
- Ammunition pickup adds 12 rounds, capped at 48; consumed once.
- Medical station heals 30 per interaction, capped at 100; repeatable and only
  offered while injured.
- HUD shows health-pack/ammo-pack counts.
- F3 shows item ownership, counts, health/ammo caps and music/audio state.
- Restart restores health, ammo, item ownership and counts.
- All pickups use the same generic item interaction path; no bespoke item
  subsystem. Rendering uses simple raylib primitives; no new artwork.

## Run

Linux:

```sh
export GLON_ROOT=/path/to/glon-game-kit-gk0
export GCS9_MATERIALS=$GLON_ROOT/experiments/gva-playable-encounter/scenes/cargo-quod.gcs
host/build/glon-gcs11 --gva specs/spaceship-quod.glon
```

Windows package:

`dist/windows/gva/run-gk1.bat` (or `run-gva.bat`).

## Documents

- `GLON-GAME-KIT.md` — architecture, ownership boundary, vocabulary.
- `GAME-KIT-CAPABILITY-MATRIX.md` — implemented/missing capabilities.
- `GAME-KIT-EXAMPLES.md` — complete small Glon/host examples.
- `GAME-KIT-AUTHORING-EXPERIMENT.md` — natural-language prompt and result.
- `../../GAME-KIT-CHECKPOINT.md` — park/resume checkpoint and handoff.

## Measurements (GK-0)

- Linux: 26.966 ms / 37.1 FPS; Glon tick 2,956,881 ns.
- Windows: 19.190 ms / 52.1 FPS (90-frame bench); tick 3,000,352 ns.
- Loader 52,420; heap high-water 35,168.
- Glon 561 lines / 19,398 B; host 10,431 lines.
- Windows package 70,228,363 B / 245 files; executable 2,251,776 B.
- Corpse geometry is only drawn for state 4; credits are drawn only while open.
  No measurable gameplay-tick regression was observed.
- No managed memory-map enlargement; frozen S1 unchanged.

These are measurements of the reference GK-1 implementation, not a claim of
engine-wide performance. The item tests add one shared interaction/render path,
not one native system per item.

## Cocoon hit/damage correction

Automated ray tests at 0.3 m, 0.6 m, 3.5 m, oblique, approach-path and
activated states all hit target 10/11, decrement cocoon health in Glon and
destroy after two hits. The AABB (1.4 x 1.4 x 1.4 around the 1.4-high billboard
whose bottom sits at y=0) matches the rendered sprite; transparent sprite
margins are inside that bound. The physical defect was feedback: the first hit
left the dormant/pulse artwork unchanged, and F3's per-frame damage value reset
to 0 on the next frame. Fixed by a persistent last-hit F3 readout, cocoon
health/target display, a damage tint after the first hit, and a short hit
flash. Collision size and weapon damage are unchanged. Hatched cocoons remain
non-targetable; dormant and activated unhatched cocoons are damageable.

## Adult death correction

The old death path selected the idle walking frame (`idx 0`), scaled it to 0.8
and anchored it at y=0.45, which produced the miniature upright alien. The
recovered AVP `aliens_g5m/death.png` was inspected, but its flat card appearance
was not convincing. State 4 now draws a reusable low-poly fallen-actor model:
segmented torso/ribs, elongated skull and jaw, four dorsal tubes, curved tail,
splayed arms and bent legs in alien proportions, lying against the floor with a
small contact shadow. `GvaCorpseStyle` supplies species colours; the same
`gva_draw_fallen_actor` path can be reused with a different scale/palette. It
cannot rotate to face the camera. Dead actors remain non-blocking, disappear
from the proximity scanner, and restart restores the living sprite. No skeletal
animation or unrelated graphics overhaul was added.

## Credits readability

Credits use the bundled DejaVu Sans face at 32 px for the top block and 29 px
for attributions, with 10 px line spacing, warm-white text and an almost opaque
near-black panel. Long URLs/lines wrap to the window width inside a scissor
region. Up/down and the mouse wheel scroll when the content exceeds the window;
`C` still opens and closes credits. The credited contributors are unchanged.
The font's Bitstream Vera licence is included under `assets/fonts/`.

## Keyboard-only controls

Arrow-key turning uses the same action map as movement and firing, so WASD and
turning can be combined. Automated tests cover frame-rate independence,
mouse-delta suppression while arrows are held, pitch cancellation, diagonal
movement while turning, and keyboard-only aim/fire at the adult. Mouse-look
remains available whenever no arrow key is held.

## Correction evidence

Packaged Windows screenshots are in `evidence/windows/`:

- `gk-win-adult-standing.png`, `gk-win-adult-fatal.png`,
  `gk-win-adult-corpse.png`, `gk-win-adult-corpse-side.png`;
- `gk-win-credits.png` and `gk-win-credits-bottom.png` at 1280x720, plus
  `gk-win-credits-full.png` at 1920x1080;
- `gk-win-keyboard-aim.png` showing keyboard-only turn/aim/fire.

Linux equivalents are under `evidence/screens/`. Regression logs are under
`evidence/tests/`.
