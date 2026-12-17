# GL-LANGUAGES-MANDARIN-INTERMEDIATE-01 — FSI 25 vocabulary-first intermediate lesson for Mandarin speakers

Date: 2026-12-16
Branch: `mandarin-intermediate-01` (separate curriculum branch)
Build: `20261216-mandarin-intermediate-01`
Course: `yue-for-mandarin-01`
Lesson: `mandarin-intermediate-25-day-01`
Status: **one intermediate lesson delivered to the existing experimental
Mandarin preview for student evaluation; four Mandarin beginner lessons remain
available; Pilot-12 candidate and acceptance environment unchanged.**

Preview (trusted HTTPS 443, existing preview credentials, `canto` / `test`):

```text
https://preview.canto.tungjung.nz/experimental/mandarin-01/student/
```

The preview home defaults to `main-1` (the four beginner lessons). The
intermediate lesson is under the second main-unit selector
`中级粤语：FSI 第25课` (`main-2`). Loopback `9483/9484` ports are internal
backends only and are never browser-facing URLs. No new root Caddy route or
reload was required.

## 1. Scope and preserved environment

- Adapted one lesson from the existing intermediate FSI Lesson 25 Session 1
  vocabulary-first material
  (`integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01.glon`,
  61 cards) for a native Mandarin-speaking student in the English-instruction
  intermediate class undertaking supplementary private study in Mandarin.
- Preserved the classroom's 14 introduced target vocabulary items (10 core +
  4 familiar), the 8 gloss-only bank words, the four build cards, all 27 recall
  cards, 16 explanation cards, the sentence-pair combination exercises,
  substitution exercises, role-play, personal response, recall and SRS.
- Replaced all English instructional prose and narration with natural
  Simplified-Chinese Mandarin explanations and Mandarin narration, while
  keeping target Cantonese text in Traditional Chinese with Jyutping and
  adding explicit Mandarin–Cantonese grammar/vocabulary comparisons.
- Reused existing shared Cantonese recordings, stable vocabulary identifiers
  (`w:*`/`cm-*`), build token surfaces, card audio ids and shared immutable
  assets. No new Cantonese recordings were generated and no target recording
  was silently substituted.
- Used the previously accepted Mandarin voice and speaking rate:
  `zh-CN-XiaoxiaoNeural`, `zh-CN`, rate `-5%`, output
  `audio-24khz-48kbitrate-mono-mp3`, Azure REST pipeline, deduped by
  `sha256(text)`.
- Did not modify the Pilot-12 candidate
  (`docs/design/class-enrolment-01/candidate/`: `SHA256SUMS` verified),
  `/var/tmp/glon-class-enrolment-01-preview`, the shared preview, the
  production database, the account server, the Glon runtime or frozen S1.
- Kept the original `mandarin/course.json`, the four beginner lessons,
  selections, narration sidecars and their 173 narration clips unchanged. The
  combined preview manifest is new (`mandarin/course-intermediate-preview.json`)
  and the new source lives in `mandarin/intermediate/`.
- Builder improvements used for this milestone: optional `--course` manifest,
  per-lesson narration source roots, runtime parser-limit validation (511-cell
  card block, 512-byte string literal), explicit declared missing-recording and
  audio-relink handling, existing-recording-only Cantonese narration resolution,
  safe staged preview swap, and mutable-inode isolation (shared immutable
  assets hard-linked; mutable shared scripts independently copied).
- Standing artefact-retirement policy followed: only the existing
  `/var/tmp/glon-fsi-mandarin-01-preview` tree was rebuilt in place; no new
  deployment tree, candidate staging copy, database backup or experiment
  worktree was created. No deletion of old artefacts was performed.

## 2. Lesson content and Mandarin–Cantonese comparisons

`mandarin/intermediate/lessons/mandarin-intermediate-25-day-01.glon`:
61 cards — 16 `explain`, 14 `introduce`, 27 `recall`, 4 `build`.

The vocabulary-first sequence is preserved from the English source:

1. Opening explanation and orientation — now Mandarin.
2. 14 new words, each `introduce` (audio + Mandarin gloss/explanation) then
   `recall` (Mandarin cue → speak → reveal): 雖然, 但係, 眼瞓, 瞓唔著, 仲係,
   有時, 練習, 唔舒服, 兩年, 女朋友, 忙, 每日, 返工, 學.
3. Gloss-only bank: 勤力, 讀書, 畢唔到業, 結咗婚, 好多, 怕, 每晚, 三年.
4. Two phrase builds (雖然眼瞓, 但係瞓唔著), then full-sentence build and
   backward build-up for 雖然眼瞓，但係瞓唔著.
5. Grammar explanation, recall/answer, subject omission, six FSI Drill 12
   pairs with full-sentence build for pair 1, two substitutions (三年, 好攰),
   role-play A/B, personal response and final recall.
6. Lesson completion enrolls the lesson's word/sentence tokens in the existing
   spaced-repetition scheduler under `yue-for-mandarin-01`.

Mandarin explanations explicitly cover the relevant differences: English→
Mandarin narration replacement; Cantonese `雖然…但係…` vs Mandarin
`虽然……但是……`; Cantonese `係` (hai6) vs Mandarin `是`; `唔`/`唔該`/`唔舒服`/
`瞓唔著`/`聽唔明` negative structures vs Mandarin `不`; `咗` vs `了`;
`佢` covering he/she/it; `識講` and `聽得明` ability structures; `好` as
“很”; `每日` vs `每天`; `返工` vs `上班`; `睇` vs `看`; `啲嘢`/`嘢` vs `东西`;
`好多` vs `很多`; `仲係`/`有時` placement; `瞓唔著` potential complement;
`畢唔到業` and the older FSI form `唔畢得業`; `攰` as a Cantonese-specific word;
and `咁`/`仲有冇`/`呀` in the role-play question.

## 3. Comparison with the corresponding English lesson

| Item | English vocabulary-first source | Mandarin intermediate edition |
|---|---|---|
| Source | `vocabulary/fsi-original-25-day-01.glon` | `mandarin/intermediate/lessons/mandarin-intermediate-25-day-01.glon` |
| Lesson id / bundle | `fsi-original-25-day-01` | `mandarin-intermediate-25-day-01` |
| Cards | 61: 16 explain, 14 introduce, 27 recall, 4 build | **identical structure/order**: 61: 16 explain, 14 introduce, 27 recall, 4 build |
| Target vocabulary | 10 core + 4 familiar introduced; 8 gloss-only | **all 14 introduced + all 8 gloss-only preserved** |
| Targets / build tokens / readings | Cantonese Traditional + Jyutping | **identical target text, Jyutping, lexIds, audio ids, build tokens** |
| Instructional language | English explanations/cues | Natural Mandarin (Simplified Chinese) |
| Narration | English `en-NZ-MollyNeural` + Cantonese target where narrated (28 sidecar cards) | Every card (61/61) narrated in Mandarin `zh-CN-XiaoxiaoNeural` rate `-5%` + reused Cantonese `zh-HK-WanLungNeural` stimulus/answer |
| Audio reuse | Shared Cantonese prototype recordings | **same shared Cantonese recordings reused**; 39 unique Cantonese clips in narration, 79 shared audio ids referenced (68 not previously in the four beginner lessons); no new Cantonese generated |
| Missing recordings | 8 gloss-only words lack isolated audio; 2 phrase builds have empty audio | **explicitly declared and displayed** — 2 phrase builds and 8 gloss-only words identified; no substitute audio ids |
| Parser limits | 61 cards, runtime card block 481 cells, strings <512 bytes | 61 cards, runtime card block **481 cells ≤ 511**, longest runtime string **511 bytes ≤ 512**, max narration segments **7 ≤ 8** |
| SRS / progress identity | `cantonese-foundations:lex:w:…` | `yue-for-mandarin-01:lex:w:…` under unchanged Mandarin course; no cross-course collision |
| Mastery features | vocabulary-first, builds, substitution, recall, SRS | retained; independent Cantonese replay button verified before recall reveal on stimulus cards and on introduce cards |

The Mandarin lesson uses 102 `zh` narration segments (81 unique generated
clips) and 55 `yue` segments (39 unique existing Cantonese clips). Combined
preview totals: 5 lessons, 221 cards, 468 narration segments (330 `zh` + 138
`yue`), 253 unique Mandarin clips, 148 shared Cantonese audio resources.

## 4. Audio and browser verification

Validation (`mandarin/intermediate/validation-report.json`,
`python3 tools/validate_mandarin_lesson.py`):

- `MANDARIN_VALIDATION_OK`: 5 lessons, 221 cards, 60 target expressions, 124
  lexicon entries, 148 shared audio resources linked, **0 missing files**,
  intended missing recordings explicitly declared.
- Intermediate lesson: 61 cards, bundle hash `bd3aaced`, card block 481 cells,
  max string literal 511 bytes, 61/61 narrated cards, 157 segments
  (102 `zh` + 55 `yue`), max 7 segments per card, 81 unique Mandarin clips,
  39 unique existing Cantonese clips.
- Every `zh` segment: no Latin/digits, no Cantonese-specific characters, no
  Cantonese target expression, voice `zh-CN-XiaoxiaoNeural`, lang `zh`,
  rate `-5%`, provider `azure`, kind `narration`, matching text hash, file
  size and MP3 magic; 81/81 audio files present.
- Every `yue` segment resolves to exactly one existing shared
  `zh-HK-WanLungNeural` recording with exact text match. No new Cantonese
  recordings were created. 148/148 shared Cantonese audio references across
  the combined preview still have `approved: false` in the shared prototype
  manifest and are reported in `unapprovedSharedAudioResources` (not silently
  treated as approved).
- Declared relink: `w:瞓唔著` uses existing shared clip `word-fan3-m4-zoek6`
  whose stored source text is `瞓唔着`; declared in `audioRelink`, not
  substituted.
- Declared missing: `雖然眼瞓` and `但係瞓唔著` phrase build cards have no
  isolated recording (empty audio id; no substitute yue segment or clip);
  the 8 gloss-only words have no isolated lexicon audio id and are surfaced in
  one explanation card.

Browser evidence (`tools/test_mandarin_intermediate.js`,
`docs/design/mandarin-intermediate-01/browser-test-results.json`):
**`MANDARIN_INTERMEDIATE_ACCEPT_OK`** against the public trusted HTTPS URL
with `fixture: false`:

- API: 5-lesson curriculum with two main units; four beginner lessons in
  `main-1`, intermediate in `main-2`; deploy-meta build/experiment and 61
  intermediate cards; 401 manifest entries (148 shared + 253 narration);
  all 4 beginner sidecars (40 cards each) and bundles HTTP 200; all **401
  referenced audio URLs returned HTTP 200** with expected content types;
  no English voice or unintended `en` segments.
- Desktop 1280×900: home keeps four beginner lessons; second main unit lists
  the intermediate lesson; goals screen Simplified Chinese; card 1 plays
  accepted Mandarin narration and `0.75×` applies to live narration; full
  61-card walk with 14 introduces, 27 recalls (answers hidden before reveal,
  reveal plays separate audio), 4 builds assembled correctly, 16 explains;
  independent Cantonese replay on card 3 (`雖然`) plays `word-seoi1-jin4.wav`
  with zero `nar-zh-*` requests; completion screen `完成本课` / 61 cards;
  progress keyed under `yue-for-mandarin-01` / `mandarin-intermediate-25-day-01`;
  34 SRS items including intermediate word keys; English course progress
  preserved; due review session opens in Simplified Chinese; zero console or
  page errors and zero failed requests.
- Beginner availability: all four beginner lessons (`mandarin-01` through
  `mandarin-04`) open from `main-1`, show Simplified goals and start at card
  1/40 with narration bar.
- Mobile 390×844: no horizontal overflow on home/main-unit/lesson; `main-2`
  shows intermediate title; card 3 shows `雖然` / `seoi1 jin4`; independent
  Cantonese replay requests `word-seoi1-jin4.wav` only; word popover works;
  zero console errors.
- Service worker: registered at
  `https://preview.canto.tungjung.nz/experimental/mandarin-01/` with new build
  cache `glon-path-experimental_mandarin-01-20261216-mandarin-intermediate-01`.

Frozen Pilot-12 checks were re-run unchanged on this branch:
`tests/class-enrolment-01/mandarin_edition.py` **71/71 PASS**
(`CLASS_MANDARIN_EDITION_OK`), `pre_acceptance.py` **33/33 PASS**
(`CLASS_MANDARIN_PRE_ACCEPTANCE_OK`), candidate `SHA256SUMS` verified; live
Pilot-12 preview `/var/tmp/glon-class-enrolment-01-preview` untouched.
`/var/tmp/glon-fsi-mandarin-01-preview` isolation check against the shared
vocabulary baseline and Pilot-12 preview: **problems: []**, 38 mutable
independent files, 1,178 immutable entries (924 shared), no mutable symlinks.

## 5. Incremental storage and speech-generation cost

Speech generation (`mandarin/intermediate/narration/generation-report.json`,
2026-12-16, Azure Speech F0, key never logged):

| Metric | Intermediate lesson | Combined preview |
|---|---:|---:|
| Mandarin narration clips | 81 generated (0 reused within lesson) | 253 unique (173 existing + 80 unique new) |
| Requests / generated characters | 81 / 3,463 | — |
| Mandarin MP3 bytes | 4,848,912 (~4.62 MiB) | 14,488,992 (~13.82 MiB) |
| Wall / synthesis time | 115.911 s / 115.791 s | — |
| Azure F0 usage 2026-12 | 8,007 → 11,470 chars (+3,463) | 488,530 of 500,000 remaining |
| Incremental Azure cost | **$0.00** (F0 free tier) | — |

Note: one generated clip (`nar-zh-7bcf262572`) has the same text/resource id
as lesson 1's existing clip; the combined preview manifest counts 80 unique new
Mandarin clips (4,804,560 bytes) while the intermediate source contains 81
generated clips (4,848,912 bytes). Generation completed with a few transient
HTTP 429 retries.

Storage measured 2026-12-16:

- Repository adds 81 MP3s (4,848,912 B), lesson bundle 31,188 B, selection
  20,170 B, narration sidecar 33,484 B, validation report 20,303 B and small
  manifests (~4.9 MiB of audio source; ~4.7 MiB incremental data).
- Preview `/var/tmp/glon-fsi-mandarin-01-preview`: 1,102,833 B metadata/shell
  + 14,488,992 B independent Mandarin narration copies = **15,591,825 B
  (~14.87 MiB) independent files**; 924 immutable entries / 44,473,172 B
  (~42.4 MiB) are hard-linked shared assets and add no duplicated data blocks.
  Relative to the four-lesson preview this adds ~80 unique Mandarin clips
  (~4.58 MiB) plus ~0.27 MiB metadata (manifest +137 KB, lexicon +75 KB, new
  bundle/sidecar ~65 KB); the 68 additional shared Cantonese audio resources
  and 924 shared assets are hard links to existing baseline files.
- No new deployment/backup/worktree tree; `df -h /`: 25G used / 40G (66%),
  13G available; `df -h /tmp`: 210M / 987M (22%). Old preview was replaced
  atomically by the builder inside `/var/tmp` (safe staging swap).

## 6. Outstanding teacher-review requirements

**No native-speaker sign-off is claimed.** Before using this lesson beyond
student evaluation, a Mandarin and Cantonese teacher must review/record:

1. **Mandarin pedagogy and language** — all Simplified-Chinese explanations,
   prompts, glosses, cues, tone descriptions, comparison notes and narration
   scripts for naturalness and accuracy, including the 14 introduced words,
   the 8 gloss-only words, FSI old-form versus modern `畢唔到業`, and the
   Mandarin–Cantonese differences.
2. **Cantonese recordings** — the lesson reuses 68 shared Cantonese audio
   resources not previously in the four beginner lessons (79 shared ids total
   in the lesson; 39 unique Cantonese clips in the narration sidecar). All 148
   shared clips in the combined preview manifest retain prototype provenance
   `approved: false`. The teacher must review/approve these shared recordings
   or replace them through the existing teacher recording/pronunciation-review
   workflow; this milestone did not generate new Cantonese audio.
3. **Explicit missing recordings** — two phrase build cards
   (`雖然眼瞓`, `但係瞓唔著`) have no isolated Cantonese recording and keep an
   empty audio id; the 8 gloss-only words (`勤力`, `讀書`, `畢唔到業`,
   `結咗婚`, `好多`, `怕`, `每晚`, `三年`) have no isolated word audio in the
   lexicon. (`三年` has an existing shared narration clip used in the
   substitution narration, but no isolated lexicon word audio.) These are
   declared rather than substituted; teacher should record/approve or confirm
   the omissions.
4. **Pronunciation/relink confirmation** — `瞓唔著` uses the existing shared
   clip whose manifest text is the variant `瞓唔着` through the declared
   `audioRelink`; confirm the reading/pronunciation and the target spelling.
5. **Student evaluation** — collect feedback on Mandarin explanations,
   lesson length (61 cards), vocabulary-first cadence (introduce + recall; no
   separate listen card, matching the English vocabulary prototype),
   build/chip usability for the two missing-audio phrase builds, substitution/
   role-play tasks, and SRS pacing. Do not expand to further lessons until
   feedback is obtained.
6. **Existing beginner review** — the four Mandarin beginner lessons and
   their outstanding review requirements are unchanged and preserved.

## 7. Reproduce and files

- Combined preview manifest:
  `integrations/glon-languages-card-lessons/mandarin/course-intermediate-preview.json`
- Intermediate source/README/selection/lesson:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/`
- Narration manifest/report/sidecar/audio:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/narration/`
  and `audio/narration/`
- Validation report:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/validation-report.json`
- Tools:
  `integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py`,
  `make_mandarin_narration.py`, `validate_mandarin_lesson.py`,
  `test_mandarin_intermediate.js`
- Evidence:
  `docs/design/mandarin-intermediate-01/browser-test-results.json` and PNG
  screenshots (desktop home/intermediate/card 1/build 35/completion/review,
  mobile home/card 3).
- OpenViking record:
  `viking://resources/glon-languages/gl-languages-mandarin-intermediate-01.md`.
- Git commit: this branch commit (see `git log -1 -- docs/design/GL-LANGUAGES-MANDARIN-INTERMEDIATE-01.md`).
