# GK-1 Game Kit demonstration

Experimental branch: `glon-game-kit-gk0`, from accepted GVA-2 `f134b45`.
The playable GVA-2 baseline remains on `gva-scuttlers-cocoons`.

## Controls

| Action | Input |
|---|---|
| Primary fire | SPACE |
| Alternative fire | Left mouse |
| Move | WASD |
| Aim/look | Mouse |
| Interact | E |
| Restart | R |
| Credits | C |
| Music toggle | M |
| Diagnostics | F3 |
| Exit | Esc |

F is retired. Jumping is intentionally unbound so a future jump action can use
another binding without taking Space from primary fire.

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

## Measurements (GK-0)

- Linux: 38.137 ms / 26.2 FPS; Glon tick 4,496,314 ns.
- Windows: 19.415 ms / 51.5 FPS (90-frame bench); tick 3,652,504 ns.
- Loader 52,420; heap high-water 35,168.
- Glon 561 lines / 19,398 B; host 10,092 lines.
- Windows package 67,420,148 B / 239 files; executable 2,238,976 B.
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
recovered AVP `aliens_g5m/death.png` death art is now cropped to its alpha
bounds (`death-corpse-lit.png`, 126x49) and drawn as a floor-aligned textured
plane 1.8 x 0.7 m at y=0.025, oriented by the actor heading. It cannot rotate to
face the camera. Dead actors remain non-blocking, disappear from the proximity
scanner, and restart restores the living sprite. No skeletal system or
unrelated graphics work was added.
