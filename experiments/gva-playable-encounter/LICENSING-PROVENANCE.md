# QUOD texture licensing and provenance

## Verified licence

Official source: https://daivuk.itch.io/quod-textures
Author: David St-Louis (Daivuk)
Licence: **CC0 1.0 Universal (Public Domain Dedication)**

The official page was checked on 2026-11-19. It states:

> License: CC0 1.0 Universal (Public Domain) To the extent possible under law,
> David St-Louis (Daivuk) has waived all copyright and related or neighboring
> rights to these textures. You can copy, modify, distribute, and perform the
> work, even for commercial purposes, all without asking permission.

This supersedes the earlier Phase A assumption that the textures could not be
incorporated. The permission is for the officially released texture collection.
It does not extend to QUOD source code, music, models, levels or other assets
not included in that collection.

## Archive

Owner-supplied archive:
`C:\Users\anon_\Downloads\QUOD_textures.zip`

- 88 PNG textures; 11 selected for the cargo correction (96,237 disk bytes)
- 642,963 bytes
- SHA-256 `e255c370af6329c2d87a72113b057d805e09d5addc61592811d8db7342530e9f`

## Included resources

Selected from the archive, copied under `assets/quod/`:

| Local file | Source | Dimensions | Role |
|---|---|---|---|
| quod-bulkhead.png | tex8.png | 128x128 | wall/bulkhead |
| quod-floor.png | tex90.png | 192x128 | floor |
| quod-door.png | tex84.png | 128x128 | door |
| quod-machinery.png | tex43.png | 128x128 | machinery |
| quod-rack.png | tex193.png | 128x128 | electronic rack |
| quod-control.png | tex52.png | 64x64 | control panel |
| quod-container.png | tex91.png | 64x64 | cargo container |
| quod-vent.png | tex25.png | 64x64 | ventilation |
| quod-hazard.png | tex184.png | 14x128 | hazard band |
| quod-indicator.png | tex192.png | 31x49 | alpha-bearing indicator |
| quod-lightstrip.png | tex186.png | 11x89 | emissive light strip |

The full CC0 legal text is in `licenses/CC0-1.0.txt` and is copied into the
Windows bay package. Voluntary acknowledgement: textures by Daivuk (David
St-Louis), QUOD texture collection, CC0 1.0. No endorsement by the author is
implied.

## GVA reused assets

GVA reuses the accepted GLON vs ALIEN G6f.2 asset conversions without modifying
their source art:

- `assets/weapons/pulse-rifle-hands.png` and its README: owner-supplied
  GLON AVP pulse-rifle reference/conversion; hand-masked 768x406 transparent
  crop. See `assets/weapons/README.md`.
- `assets/alien/frames/{idle,walk1,walk2,attack}.png` (legacy fallback) and
  `assets/alien/directional/{idle,front1,front2,threeq,side,rear,attack}.png`:
  crops from the owner-supplied alien animation reference, normalized by the
  AVP pipeline. Directional provenance and source-sheet caveats are in
  `assets/alien/directional/README.md`; the legacy frames remain in
  `assets/alien/README.md` and `REFERENCE-README.md`.
- `assets/audio/sfx/{rifle_shot,cargo_impact,alien_shriek,wall_thud,door_open,door_close}.wav`:
  CC0 1.0 Freesound recordings listed in `assets/audio/sfx/SOURCE.txt`, with the
  conversions described there.
- `assets/scuttlers/*.png` and `scuttler_sheet.png`: the accepted AVP G6h
  extracted frames and owner-supplied source sheet. The 64x32 RGBA frames are
  used directly; provenance and extraction notes are in the AVP
  `G6H-SCUTTLER-INVASION-REPORT.md` and `G6H2-SCUTTLER-WORLD-TRACKER-REPORT.md`.
  No creator name beyond the original credits' "GRAPHICS SUPPLIED ART / PYTHON
  PILLOW" was recovered; none is invented.
- `assets/cocoons/*.png`: the accepted AVP G6j/G6j.3 owner-supplied cocoon
  artwork and extracted animation frames. See the AVP
  `G6J3-COCOON-ANIMATION-ACCEPTANCE-REPORT.md`; the approved floor anchor and
  accepted feet limitation are preserved.
- `assets/audio/music/ambient_loop.wav`: exact AVP runtime file, SHA-256
  `679a60117ab498983a70afecabc1e38c5081c0678ee4a58cb05dd7496e9aa811`.
  Source: "Alien Spaceship Interior Ambience 04 Sci-Fi Engine Hum & Electronics"
  by Tommaso Motteran, Freesound 873687, CC BY 4.0:
  https://freesound.org/people/TommasoMotteran/sounds/873687/.
  Source WAV SHA-256 `1280420e42c743f7dd243860a40f91b7324e264b2a3e503bd1893d85d0fd3a1e`.
  AVP played it with gain 3.0 at 60% volume; GVA raylib uses 1.80. Full notes in
  `assets/audio/music/SOURCE.txt` and `licenses/CC-BY-4.0.txt`.

The 11 QUOD PNGs remain CC0 1.0 as described above. GVA adds no generated or
third-party art beyond these reused conversions.
