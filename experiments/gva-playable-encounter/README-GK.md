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

- Linux: 35.822 ms / 27.9 FPS; Glon tick 5,157,481 ns.
- Windows: 22.289 ms / 44.9 FPS (90-frame bench); tick 3,333,756 ns.
- Loader 52,420; heap high-water 35,168.
- Glon 561 lines / 19,398 B; host 9,905 lines.
- Windows package 57,225,048 B / 228 files; executable 2,233,344 B.
- No managed memory-map enlargement; frozen S1 unchanged.

These are measurements of the reference GK-1 implementation, not a claim of
engine-wide performance. The item tests add one shared interaction/render path,
not one native system per item.
