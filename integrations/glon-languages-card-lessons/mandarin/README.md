# GL-LANGUAGES-MANDARIN-01 source

This directory contains the four-lesson Simplified-Chinese/Mandarin edition
course for native Mandarin speakers learning Cantonese.

- `course.json` — four-lesson course manifest (`yue-for-mandarin-01`),
  lesson/bundle ids, titles, source and selection paths.
- `lessons/mandarin-01-day-01.glon` … `mandarin-04-day-01.glon` — 40-card
  data-only lessons: L1 greetings/self-introduction, L2 surnames/residence,
  L3 polite titles/apology, L4 requests/repetition and ability. Combined 160
  cards, 46 introduced target expressions, 16 substitution variants, 15 build
  cards and cumulative review.
- `selection.json`, `selection-02.json`, `selection-03.json`,
  `selection-04.json` — course/lesson ids, target lists, Mandarin glosses,
  shared audio ids, per-slide token alignments and character glosses.
- `audio/narration/` — 173 generated Mandarin narration MP3 clips
  (`zh-CN-XiaoxiaoNeural`, 24 kHz 48 kbps mono MP3; 50 reused from 01A and 123
  generated for 02).
- `narration/` — generation report, Mandarin narration manifest and ordered
  Mandarin+Cantonese narration sidecar for each lesson.
- `ui/` — Simplified-Chinese UI templates and localized card/progressive engine
  sources used by the build tool.
- `evaluation/` — operator root Caddy snippet and loopback fixture config.
- `validation-report.json` — generated course-level validation evidence.

Build and test:

```sh
python3 integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py --audit
python3 integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py \
  --preview-root /var/tmp/glon-fsi-mandarin-01-preview \
  --report integrations/glon-languages-card-lessons/mandarin/validation-report.json
```

See `docs/design/GL-LANGUAGES-MANDARIN-02.md` for the four-lesson delivery
report (browser/offline evidence, incremental storage, audio generation cost,
identifiers and validation), `docs/design/GL-LANGUAGES-MANDARIN-01.md` and
`docs/design/GL-LANGUAGES-MANDARIN-01A.md` for the earlier milestones, and
`docs/design/GL-LANGUAGES-MANDARIN-01-ACTIVATION.md` for the operator root
Caddy activation runbook.

## Intermediate expansion (FSI 25–30)

`intermediate/` contains the complete Mandarin-instruction intermediate course
(44 sessions, FSI Lessons 25–30, 1,702 cards) built on the preserved FSI 25
Session 1 prototype. `course-intermediate-preview.json` combines the four
accepted beginner lessons (`main-1`, “初级粤语（普通话讲解）”) with the 44
intermediate lessons grouped by FSI chapter (`main-2`, “中级粤语（FSI
第25–30课）”). The evaluation questionnaire is copied to the isolated preview
at `/experimental/mandarin-01/evaluation/`. See
`docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.md` and
`intermediate/README.md` for the delivery record and verification. The public URL is active at
`https://preview.canto.tungjung.nz/experimental/mandarin-01/` on trusted HTTPS;
loopback `9483/9484` ports are internal backends only and are never
browser-facing user URLs. Teacher-controlled class edition assignment is
described as a design proposal only in
`docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01-PROPOSAL.md`.

### Intermediate lesson (separate curriculum branch)

`GL-LANGUAGES-MANDARIN-INTERMEDIATE-01` adds one FSI Lesson 25 Session 1
vocabulary-first intermediate Mandarin lesson under `intermediate/` and the
combined preview manifest `course-intermediate-preview.json` (four beginner
lessons in `main-1` + intermediate lesson in `main-2`). The original
`course.json`, beginner lessons and 173 narration clips remain unchanged.
See `intermediate/README.md` and
`docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-01.md`.
