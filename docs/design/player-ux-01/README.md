# Player UX evidence — 2026-12-10

Build: `20261210-player-ux-01`
Design record: `../GL-LANGUAGES-PLAYER-UX-REFINEMENT-01.md`

## Files

- `player-ux-01.patch` — exact changes to `web/host.js`, `web/style.css` and
  `web/student/app.js`, against `20261210-audio-prefs-01`.
- `generate-prompt-roles.py` — reference build-time generator for the
  `prompt-roles/*.json` sidecars.
- `prompt-roles-example.json` — roles for `fsi-original-25-day-01`, the lesson
  used for the prompt screenshots.
- `screenshots/before-*` — build `20261210-audio-prefs-01`, port 9466.
- `screenshots/after-*` — build `20261210-player-ux-01`, port 9466.
- `screenshots/after-example-1440x900.png` — the requested
  `Say: … Take your time.` example.

## Font note

The test container has no system CJK font. Every screenshot injects
[Noto Sans HK](https://fonts.google.com/noto/specimen/Noto+Sans+HK) into the
lesson frame so the Cantonese text is legible. The injection changes glyph
shapes only; the panel geometry, CSS and measured layout are the app's own.
Before/after pairs use the same injection.

## Reading the pairs

| Pair | What it shows |
|---|---|
| `before-noto-prompt-1440x900` / `after-noto-prompt-1440x900` | one bold paragraph becomes instruction / sentence hierarchy |
| `before-noto-popup-1440x900` / `after-noto-popup-1440x900` | top overlay without close becomes a lateral panel in the right gutter |
| `before-noto-popup-1024x768` / `after-noto-popup-1024x768` | fixed panel and no close becomes a contained anchored panel with close |
| `before-noto-popup-390x844-mobile` / `after-noto-popup-390x844-mobile` | small top panel becomes a dismissible bottom sheet above the nav |
| `after-noto-popup-768x1024` | tablet anchored panel, zero navigation overlap |
| `after-noto-popup-720x450` | 200% zoom-equivalent short viewport, bottom sheet |
| `after-noto-prompt-390x844-mobile` | mobile prompt hierarchy |

Measurements (panel size, position, navigation overlap, close/scroll state) are
recorded in section 4 of the design record.
