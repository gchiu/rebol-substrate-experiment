# GL-LANGUAGES-MANDARIN-01 source

This directory contains the first Simplified-Chinese/Mandarin edition lesson
for native Mandarin speakers learning Cantonese.

- `lessons/mandarin-01-day-01.glon` — 40-card data-only lesson (12 introduced
  target expressions, 3 build cards, 3 substitution variants).
- `selection.json` — course/lesson ids, target list, Mandarin glosses, shared
  audio ids and per-slide token alignments.
- `audio/narration/` — 50 generated Mandarin narration MP3 clips (`zh-CN-XiaoxiaoNeural`, 24 kHz 48 kbps mono MP3) for 01A.
- `narration/` — generation report, Mandarin narration manifest and the ordered
  Mandarin+Cantonese narration sidecar.
- `ui/` — Simplified-Chinese UI templates and localized card/progressive engine
  sources used by the build tool.
- `evaluation/` — operator root Caddy snippet and loopback fixture config.
- `validation-report.json` — generated validation evidence.

Build and test:

```sh
python3 integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py --audit
python3 integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py \
  --preview-root /var/tmp/glon-fsi-mandarin-01-preview \
  --report integrations/glon-languages-card-lessons/mandarin/validation-report.json
```

See `docs/design/GL-LANGUAGES-MANDARIN-01.md` and
`docs/design/GL-LANGUAGES-MANDARIN-01A.md` for the implementation report,
spoken narration architecture, browser/offline evidence, limitations, generation
cost and measured disk usage, and
`docs/design/GL-LANGUAGES-MANDARIN-01-ACTIVATION.md` for the operator root
Caddy activation runbook. The target public URL is
`https://preview.canto.tungjung.nz/experimental/mandarin-01/`; it awaits
operator root Caddy activation (the isolated loopback path fixture
`https://127.0.0.1:9484/experimental/mandarin-01` was used for pre-activation
browser tests and is not a browser-facing user URL).
