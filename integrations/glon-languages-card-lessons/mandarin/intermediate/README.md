# GL-LANGUAGES-MANDARIN-INTERMEDIATE-02 source

The complete Mandarin-instruction Cantonese intermediate course for FSI Lessons
25–30 (44 sessions). The original FSI 25 Session 1 vocabulary-first prototype
(`mandarin-intermediate-25-day-01`, 61 cards) is preserved unchanged; the other
43 FSI sessions are converted from the English intermediate source lessons with
a vocabulary-first block and natural Simplified-Chinese explanations.

- `course.json` — 44-lesson intermediate course manifest (`yue-for-mandarin-01`,
  experiment `GL-LANGUAGES-MANDARIN-INTERMEDIATE-02`, build
  `20261217-mandarin-intermediate-02`).
- `lessons/mandarin-intermediate-25-day-01.glon` — preserved 61-card prototype.
- `lessons/mandarin-intermediate-<chapter>-day-<session>.glon` — 43 new
  vocabulary-first lessons (8 introduced words, introduce + recall before the
  source sentences; source Cantonese targets/Jyutping/build tokens/audio ids
  preserved; every card narrated in Mandarin plus reused shared Cantonese
  recordings).
- `selection.json` — preserved prototype selection.
- `selections/<lessonId>.json` — lexicon, alignments, goals and declared audio
  provenance per new lesson.
- `translations/` — source translation JSON records (one per converted English
  lesson) and `SCHEMA.md`; used by
  `tools/build_mandarin_intermediate_expansion.py --write` for reproducibility.
- `audio/narration/` — generated Mandarin narration MP3 clips
  (`zh-CN-XiaoxiaoNeural`, rate `-5%`, 24 kHz 48 kbps mono MP3); the 81
  prototype clips are retained and new clips are deduplicated by text hash.
- `narration/manifest.json` — generated Mandarin narration manifest.
- `narration/<lessonId>.json` — bundle-hash-matched ordered narration sidecars
  written by the preview builder.
- `narration/generation-report.json` — incremental generation report.
- `validation-report.json` — combined 48-lesson preview validation report.

The combined preview manifest is
`../course-intermediate-preview.json`: four accepted beginner lessons under
`main-1` (“初级粤语（普通话讲解）”) and the 44 intermediate lessons grouped by
FSI chapter under `main-2` (“中级粤语（FSI 第25–30课）”). The original
`../course.json`, four beginner lessons, their 173 narration clips, and all
Pilot-12 candidate files are unchanged.

Build, validate and test:

```sh
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_intermediate_expansion.py --write
python3 integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py \
  --course integrations/glon-languages-card-lessons/mandarin/intermediate/course.json \
  --jobs 6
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
GLON_MANDARIN_EVIDENCE=docs/design/mandarin-intermediate-02 \
GLON_MANDARIN_COURSE_RESULT=docs/design/mandarin-intermediate-02/browser-test-results.json \
node integrations/glon-languages-card-lessons/tools/test_mandarin_intermediate_course.js
```

Preview URLs (existing trusted HTTPS preview credentials):

```text
https://preview.canto.tungjung.nz/experimental/mandarin-01/student/
https://preview.canto.tungjung.nz/experimental/mandarin-01/evaluation/
```

See `docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.md` for the delivery
record, curriculum comparison, verification, teacher-review requirements,
incremental storage/speech cost and OpenViking record.
