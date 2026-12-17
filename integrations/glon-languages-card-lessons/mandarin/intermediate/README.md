# GL-LANGUAGES-MANDARIN-INTERMEDIATE-01 source

One intermediate Mandarin-instruction Cantonese lesson adapted from the
classroom's FSI Lesson 25 Session 1 vocabulary-first material
(`../vocabulary/fsi-original-25-day-01.glon`).

- `course.json` — single-lesson intermediate course manifest for narration
  generation (`GL-LANGUAGES-MANDARIN-INTERMEDIATE-01`, build
  `20261216-mandarin-intermediate-01`, course `yue-for-mandarin-01`).
- `lessons/mandarin-intermediate-25-day-01.glon` — 61-card data-only lesson:
  16 explain, 14 introduce, 27 recall, 4 build; same card order, target
  Cantonese text, Jyutping, lexIds, audio ids and build tokens as the English
  vocabulary-first source; English instructional prose replaced with natural
  Mandarin and Mandarin–Cantonese comparisons; every card has ordered
  `zh:`/`yue:` narration.
- `selection.json` — targets, Mandarin glosses, 29 target alignments, 55
  lexicon rows, char glosses, declared audio relink and missing recordings.
- `audio/narration/` — 81 generated Mandarin narration MP3 clips
  (`zh-CN-XiaoxiaoNeural`, rate `-5%`, 24 kHz 48 kbps mono MP3).
- `narration/manifest.json` — generated Mandarin narration manifest.
- `narration/mandarin-intermediate-25-day-01.json` — bundle-hash-matched
  ordered narration sidecar written by the preview builder.
- `narration/generation-report.json` — incremental generation report
  (clips, characters, bytes, time, Azure usage, cost).
- `validation-report.json` — combined five-lesson preview validation report
  written with `--course mandarin/course-intermediate-preview.json`.

The combined preview manifest is
`../course-intermediate-preview.json` (the four beginner lessons under
`main-1` plus the intermediate lesson under `main-2`). The original
`../course.json`, four beginner lessons, their 173 narration clips and all
Pilot-12 candidate files are unchanged.

Build, validate and test:

```sh
python3 integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py \
  --course integrations/glon-languages-card-lessons/mandarin/intermediate/course.json --audit
python3 integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py \
  --course integrations/glon-languages-card-lessons/mandarin/course-intermediate-preview.json \
  --preview-root /var/tmp/glon-fsi-mandarin-01-preview \
  --report integrations/glon-languages-card-lessons/mandarin/intermediate/validation-report.json
python3 scripts/glon_mutable_isolation.py check /var/tmp/glon-fsi-mandarin-01-preview \
  --compare /var/tmp/glon-fsi-vocab-01-preview \
  --compare /var/tmp/glon-class-enrolment-01-preview
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
GLON_MANDARIN_EVIDENCE=docs/design/mandarin-intermediate-01 \
GLON_MANDARIN_INTERMEDIATE_RESULT=docs/design/mandarin-intermediate-01/browser-test-results.json \
node integrations/glon-languages-card-lessons/tools/test_mandarin_intermediate.js
```

See `docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-01.md` for the delivery
record, English-lesson comparison, verification, teacher-review requirements,
incremental storage/speech cost and OpenViking record. Do not expand further
until student feedback has been obtained.
