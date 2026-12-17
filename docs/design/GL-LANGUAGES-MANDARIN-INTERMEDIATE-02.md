# GL-LANGUAGES-MANDARIN-INTERMEDIATE-02 — complete FSI 25–30 Mandarin intermediate course

Date: 2026-12-17
Branch: `mandarin-intermediate-02` (reuses the preserved prototype from
`mandarin-intermediate-01` at `1fbe9a3`, replayed onto the accepted Pilot-12
baseline `34fb31b`)
Build: `20261217-mandarin-intermediate-02`
Course: `yue-for-mandarin-01`
Status: **complete Mandarin-instruction intermediate course delivered to the
existing isolated experimental preview for student evaluation; four accepted
beginner lessons preserved; Pilot-12 candidate and production unchanged.**

Preview (trusted HTTPS 443, existing preview credentials):

```text
https://preview.canto.tungjung.nz/experimental/mandarin-01/student/
https://preview.canto.tungjung.nz/experimental/mandarin-01/evaluation/
```

## 1. Scope and preserved environment

- Reused the existing Mandarin intermediate prototype lesson
  `mandarin-intermediate-25-day-01` (61 cards, FSI Lesson 25 Session 1) exactly
  as delivered in `1fbe9a3`: same targets, Jyutping, lexIds, audio ids, build
  tokens, alignment targets and declared missing/relinked audio.
- Compared the English intermediate curriculum in the existing course
  (`main-2`: FSI Lessons 25–30, 44 sessions, 938 source cards) with the
  Mandarin course and converted all 43 outstanding FSI sessions, giving 44/44
  Mandarin intermediate lessons. `unit-narration-pilot` (`narration-pilot-01`)
  is a separate spoken-teaching pilot, not part of the FSI 25–30 intermediate
  subject curriculum, and was left outside the FSI conversion.
- Preserved vocabulary-first teaching: every new lesson adds an orientation
  card and eight selected vocabulary items with verified independent shared
  Cantonese word recordings; each word is taught by `introduce` (audio +
  Mandarin gloss/usage) followed immediately by `recall` (Mandarin cue →
  Cantonese recall → reveal), before the source lesson's sentences, drills,
  builds, substitutions, reading/listening and production cards.
- Replaced English instructional prose with natural Simplified-Chinese
  Mandarin explanations. Target Cantonese remains in Traditional Chinese with
  Jyutping; explanations point out Mandarin–Cantonese differences in
  pronunciation, particles, word order, vocabulary and tone/grammar usage.
- Reused only existing shared Cantonese recordings from the verified preview
  baseline. **No new Cantonese recordings were generated, substituted or
  approved.** All shared Cantonese references retain prototype provenance
  `approved: false` and are explicitly reported for teacher review.
- Resolved missing audio only where existing source recordings matched the
  target; the prototype's two phrase builds and eight gloss-only words remain
  explicitly declared missing, and the prototype `瞓唔著`/`瞓唔着` relink is
  retained. New converted lessons had 0 missing target recordings.
- Used the accepted Mandarin narration voice and rate:
  `zh-CN-XiaoxiaoNeural`, locale `zh-CN`, rate `-5%`, output
  `audio-24khz-48kbitrate-mono-mp3`, generated through the shared Azure REST
  pipeline, deduplicated by `sha256(text)`.
- Preserved the accepted course ID `yue-for-mandarin-01`, all existing
  beginner lesson/bundle IDs, progress and SRS namespaces, path-scoped preview
  storage/service-worker scope and the Pilot-12 runtime/account/database
  architecture. The four accepted beginner lessons, their 173 narration clips,
  `mandarin/course.json` and all candidate overlay files are unchanged.
- Preview rebuilt in place at `/var/tmp/glon-fsi-mandarin-01-preview` with
  atomic staging swap; no new deployment tree, worktree, database backup,
  root Caddy route or service restart was created, and no old artefact was
  deleted.

## 2. Curriculum comparison and lessons completed

English intermediate source: `fsi-original-25` through `fsi-original-30`
(44 sessions, 938 cards: 210 explain, 719 recall, 9 build). Mandarin
intermediate course: **44 lessons, 1,702 cards** (255 explain, 358 introduce,
1,077 recall, 12 build; 358 introduced target expressions). Combined preview:
**48 lessons, 1,862 cards** with the four preserved beginner lessons (160
cards, 46 introduced target expressions; combined 404 target expressions).

Conversion result: **44 converted, 0 outstanding** in FSI 25–30. The 43 new
lessons each add 17 vocabulary-first cards (1 orientation explain + 8 introduce
+ 8 recall); the prototype lesson preserves its existing 61-card structure.

Per-chapter summary:

| FSI chapter | English sessions / cards | Mandarin lessons / cards | Introduced targets |
|---|---:|---:|---:|
| FSI 25 — Complex conversational patterns | 8 / 190 | 8 / 342 | 70 (14 prototype + 56) |
| FSI 26 — Hiring a cook | 8 / 194 | 8 / 330 | 64 |
| FSI 27 — Comparing languages | 7 / 125 | 7 / 244 | 56 |
| FSI 28 — The registered letter | 7 / 121 | 7 / 240 | 56 |
| FSI 29 — Hit by a car | 7 / 149 | 7 / 268 | 56 |
| FSI 30 — The typhoon | 7 / 159 | 7 / 278 | 56 |
| **Total** | **44 / 938** | **44 / 1,702** | **358** |

Full lesson inventory:

| Lesson id | Label | Title | English cards | Mandarin cards | Introduced targets | Lexicon rows |
|---|---|---|---:|---:|---:|---:|
| `mandarin-intermediate-25-day-01` | 中级第 1 课 | 中级第一课：虽然……但是…… | 28 | 61 | 14 | 55 |
| `mandarin-intermediate-25-day-02` | 中级第 2 课 | 中级第 2 课：我以为你已经睡了 | 22 | 39 | 8 | 23 |
| `mandarin-intermediate-25-day-03` | 中级第 3 课 | 中级第 3 课：有一点饿，有一点酸 | 20 | 37 | 8 | 24 |
| `mandarin-intermediate-25-day-04` | 中级第 4 课 | 中级第 4 课：太酸了，太咸了 | 20 | 37 | 8 | 22 |
| `mandarin-intermediate-25-day-05` | 中级第 5 课 | 中级第 5 课：你最好去睡觉 | 28 | 45 | 8 | 26 |
| `mandarin-intermediate-25-day-06` | 中级第 6 课 | 中级第 6 课：什么、哪里、什么时候都行 | 25 | 42 | 8 | 23 |
| `mandarin-intermediate-25-day-07` | 中级第 7 课 | 中级第 7 课：什么都没有、哪里都没去、谁也不认识 | 18 | 35 | 8 | 18 |
| `mandarin-intermediate-25-day-08` | 中级第 8 课 | 中级第 8 课：综合运用 | 29 | 46 | 8 | 28 |
| `mandarin-intermediate-26-day-01` | 中级第 9 课 | 中级第 9 课：厨师面试 | 27 | 44 | 8 | 28 |
| `mandarin-intermediate-26-day-02` | 中级第 10 课 | 中级第 10 课：做完了、还没做和什么时候 | 27 | 44 | 8 | 27 |
| `mandarin-intermediate-26-day-03` | 中级第 11 课 | 中级第 11 课：这样做 | 26 | 43 | 8 | 27 |
| `mandarin-intermediate-26-day-04` | 中级第 12 课 | 中级第 12 课：厨房以外 | 24 | 41 | 8 | 25 |
| `mandarin-intermediate-26-day-05` | 中级第 13 课 | 中级第 13 课：如果坏了，我一定负责 | 22 | 39 | 8 | 23 |
| `mandarin-intermediate-26-day-06` | 中级第 14 课 | 中级第 14 课：整件、常常、一个人 | 21 | 38 | 8 | 23 |
| `mandarin-intermediate-26-day-07` | 中级第 15 课 | 中级第 15 课：你在跟谁说话？ | 22 | 39 | 8 | 24 |
| `mandarin-intermediate-26-day-08` | 中级第 16 课 | 中级第 16 课：综合练习 | 25 | 42 | 8 | 26 |
| `mandarin-intermediate-27-day-01` | 中级第 17 课 | 中级第 17 课：外国人和中文 | 20 | 37 | 8 | 21 |
| `mandarin-intermediate-27-day-02` | 中级第 18 课 | 中级第 18 课：有的……有的……，哪种更难 | 18 | 35 | 8 | 21 |
| `mandarin-intermediate-27-day-03` | 中级第 19 课 | 中级第 19 课：每个人和大多数 | 18 | 35 | 8 | 21 |
| `mandarin-intermediate-27-day-04` | 中级第 20 课 | 中级第 20 课：其实、不同和一样 | 17 | 34 | 8 | 19 |
| `mandarin-intermediate-27-day-05` | 中级第 21 课 | 中级第 21 课：就像……一样，有何不同 | 16 | 33 | 8 | 21 |
| `mandarin-intermediate-27-day-06` | 中级第 22 课 | 中级第 22 课：听懂并开口说 | 21 | 38 | 8 | 23 |
| `mandarin-intermediate-27-day-07` | 中级第 23 课 | 中级第 23 课：综合运用 | 15 | 32 | 8 | 16 |
| `mandarin-intermediate-28-day-01` | 中级第 24 课 | 中级第 24 课：挂号信 | 15 | 32 | 8 | 17 |
| `mandarin-intermediate-28-day-02` | 中级第 25 课 | 中级第 25 课：图章、钥匙和抽屉 | 19 | 36 | 8 | 23 |
| `mandarin-intermediate-28-day-03` | 中级第 26 课 | 中级第 26 课：除此之外 | 17 | 34 | 8 | 21 |
| `mandarin-intermediate-28-day-04` | 中级第 27 课 | 中级第 27 课：除非……才 | 17 | 34 | 8 | 21 |
| `mandarin-intermediate-28-day-05` | 中级第 28 课 | 中级第 28 课：不如……更好 | 17 | 34 | 8 | 21 |
| `mandarin-intermediate-28-day-06` | 中级第 29 课 | 中级第 29 课：边听边说 | 21 | 38 | 8 | 24 |
| `mandarin-intermediate-28-day-07` | 中级第 30 课 | 中级第 30 课：综合运用 | 15 | 32 | 8 | 16 |
| `mandarin-intermediate-29-day-01` | 中级第 31 课 | 中级第 31 课：被车撞了 | 19 | 36 | 8 | 28 |
| `mandarin-intermediate-29-day-02` | 中级第 32 课 | 中级第 32 课：严不严重？ | 20 | 37 | 8 | 24 |
| `mandarin-intermediate-29-day-03` | 中级第 33 课 | 中级第 33 课：伤到哪里了？ | 25 | 42 | 8 | 28 |
| `mandarin-intermediate-29-day-04` | 中级第 34 课 | 中级第 34 课：在两间银行之间 | 19 | 36 | 8 | 26 |
| `mandarin-intermediate-29-day-05` | 中级第 35 课 | 中级第 35 课：有多远？ | 21 | 38 | 8 | 30 |
| `mandarin-intermediate-29-day-06` | 中级第 36 课 | 中级第 36 课：我起初打算…… | 22 | 39 | 8 | 25 |
| `mandarin-intermediate-29-day-07` | 中级第 37 课 | 中级第 37 课：听懂并说出来 | 23 | 40 | 8 | 26 |
| `mandarin-intermediate-30-day-01` | 中级第 38 课 | 中级第 38 课：台风信号 | 20 | 37 | 8 | 25 |
| `mandarin-intermediate-30-day-02` | 中级第 39 课 | 中级第 39 课：越……越…… | 23 | 40 | 8 | 27 |
| `mandarin-intermediate-30-day-03` | 中级第 40 课 | 中级第 40 课：在码头约好见面 | 24 | 41 | 8 | 27 |
| `mandarin-intermediate-30-day-04` | 中级第 41 课 | 中级第 41 课：对你有好处 | 21 | 38 | 8 | 26 |
| `mandarin-intermediate-30-day-05` | 中级第 42 课 | 中级第 42 课：包括在内与“连……都” | 22 | 39 | 8 | 26 |
| `mandarin-intermediate-30-day-06` | 中级第 43 课 | 中级第 43 课：让步与转折 | 26 | 43 | 8 | 27 |
| `mandarin-intermediate-30-day-07` | 中级第 44 课 | 中级第 44 课：听力与口语练习 | 23 | 40 | 8 | 26 |

### What was preserved and added

- Source Cantonese target text, Jyutping, build tokens, lexIds and shared audio
  ids are preserved for every converted card. Source audio ids that used a
  target-text lookup were mapped to the verified manifest resource id.
- Every new lesson has 8 selected vocabulary items verified against the shared
  lexicon and audio manifest (`resourceId == word.audio`, manifest
  `text == word.traditional`), with Mandarin gloss and a concise usage/tone
  explanation. Vocabulary rows are harmonised across the whole course so a
  word has one consistent id, reading, gloss, part of speech and audio.
- New lessons preserve the source sequence of explanation, listening/recall,
  build, substitution, role-play, personal-response and consolidation cards;
  existing shared Cantonese recordings are reused for targets and yue
  narration segments.
- Mandarin explanations explicitly cover the relevant differences from
  Mandarin (for example 係/是, 唔/不, 咗/了, 佢, 嘅/的, 啲, 喺/在, 嚟, 冇,
  咩, 睇, 好=很, 返工/上班, 咗/了, 緊/正在, 添/仲以為, 哋/形容詞重疊,
  咁 gam2/gam3, 囉/咯, 如果唔係, question-word patterns, 越嚟越, 連埋,
  㗎喇噃, 啫…都係, passive 俾, 要, 吖嘛, 撞親, 之間, 離/近, 除咗…之外,
  除非…先, 不如…啦, 只要…就, 一…就, 將, 對…, 對…有益/冇益 and
  source-era vocabulary notices).
- All lessons keep 8 target expressions in each selection, introduce/recall
  sequencing, aligned tap targets, and the existing course-scoped SRS
  enrollment and review UI.

### Identifiers and integration preparation

- Course id: `yue-for-mandarin-01` (unchanged; beginner and intermediate share
  the one Mandarin course edition and remain separate from
  `cantonese-foundations`).
- Existing beginner IDs `mandarin-01-day-01` … `mandarin-04-day-01` and
  prototype ID `mandarin-intermediate-25-day-01` are preserved. New IDs follow
  `mandarin-intermediate-<chapter>-day-<session>`.
- SRS keys remain `yue-for-mandarin-01:lex:<lexId>`; progress entries remain
  keyed by stable lesson IDs in the existing `yue-for-mandarin-01` course
  record; no new account, authentication, progress or sync database was
  created.
- The combined manifest keeps the accepted four beginner lessons under
  `main-1` (“初级粤语（普通话讲解）”) and groups the 44 intermediate lessons
  by FSI chapter under `main-2` (“中级粤语（FSI 第25–30课）”), clearly
  distinguishing the levels in the same student app.
- `build_mandarin_edition.py` gained an optional `--course` path plus
  multi-unit curriculum/narration-path support for preparing the same content
  in the existing Mandarin edition; its default four-lesson behavior and
  candidate shell remain unchanged. No accepted Pilot-12 runtime or
  account-management code was modified.

## 3. Preview evaluation experience

The isolated preview retains the accepted Simplified-Chinese player:
Mandarin narration with separate Cantonese demonstration audio, independent
`↺ 重听粤语` target replay, full narration replay, `1× / 0.75× / 0.5×` speed,
hidden recall answers until reveal, word popover practice, build tiles,
completion screen, spaced-repetition review and path-scoped offline cache.

- Home selector clearly distinguishes **初级粤语（普通话讲解）** (four accepted
  beginner lessons) from **中级粤语（FSI 第25–30课）** (44 intermediate lessons
  grouped into six FSI chapters).
- Bilingual evaluation questionnaire at
  `/experimental/mandarin-01/evaluation/` (linked as `课程反馈` from the course
  header) covers: lessons tried; clarity of Mandarin explanations; naturalness
  of Mandarin explanations; Cantonese difficulty; Cantonese pronunciation
  quality; pacing; usefulness of vocabulary and sentence exercises; preference
  compared with the English edition; confusing instructions/translations; and
  optional other comments.
- The questionnaire is mobile-friendly, bilingual Simplified Chinese/English,
  asks for **no name, email, account or other personal information**, keeps
  answers local, and provides local summary, JSON download, copy and print
  actions for handing to the teacher (nothing is uploaded automatically).

## 4. Audio generation, cost and verification

### Narration and audio metrics

- Combined preview validation: **48 lessons, 1,862 cards, 404 target
  expressions, 680 substitution variants, 920 lexicon entries, 1,589 aligned
  slides, 1,196 required shared Cantonese audio resources, 0 missing files**;
  declared missing recordings remain only the two prototype phrase builds
  (`雖然眼瞓`, `但係瞓唔著`) and the prototype eight gloss-only words (no
  isolated word audio); 48 declared `audioRelink` rows all reference the
  preserved prototype `瞓唔著`/`瞓唔着` relink (`word-fan3-m4-zoek6`).
- Every one of 1,862 cards is narrated: **3,977 ordered narration segments =
  2,995 Mandarin `zh` + 982 reused Cantonese `yue`**; maximum 8 segments per
  card; **1,335 unique Mandarin clips** and 702 unique existing Cantonese
  clips in the combined manifest. Shared Cantonese resources: 1,196,
  all retaining `approved: false` (`unapprovedSharedAudioCount: 1196`).
- The 44 intermediate lessons account for 1,163 Mandarin clips in the
  intermediate source manifest (81 preserved prototype clips + 1,082 new
  clips); the combined preview has 1,335 unique clips because one prototype
  clip is identical to a beginner-lesson clip. Mandarin narration bytes in
  the combined preview: **54,719,568 B** (intermediate source 45,079,488 B,
  including the preserved prototype clips).
- Every `zh` segment passes the validator: no Latin letters/digits, no
  Cantonese-specific characters, no Cantonese target expression, no `en`
  segments; every `yue` segment resolves to exactly one existing shared
  `zh-HK-WanLungNeural` recording. Every runtime card block is at or below
  481 cells (cap 511); the longest runtime string literal is 487 UTF-8 bytes
  (cap 512).
- No new Cantonese audio was generated, substituted or approved.

### Azure speech-generation cost

Two generation passes were used (recorded in
`narration/generation-report-run1.json` and cumulative
`narration/generation-report.json`):

| Metric | Initial pass (run 1) | Cleanup pass (run 2) | Cumulative |
|---|---:|---:|---:|
| New Mandarin clips generated | 1,102 | 1 | **1,103** |
| API requests | 1,102 | 1 | **1,103** |
| Generated characters | 28,768 | 27 | **28,795** |
| Generated MP3 bytes | 41,332,896 | 37,296 | **41,370,192** |
| Wall time | 256.393 s | 1.180 s | **257.573 s** |

Run 1 also reused 81 existing prototype clips (skipped); run 2 reused 1,162
valid clips (skipped). Run 2 replaced awkward repeated-gloss intro wording
with one clean generic narration clip; 21 orphaned earlier wording clips
(1,139,616 B) were removed from source and preview before final validation.
Final source additions are 1,082 clips / 40,230,576 B beyond the preserved
prototype 81 clips.

- Voice/locale/rate/format: `zh-CN-XiaoxiaoNeural`, `zh-CN`, `-5%`,
  `audio-24khz-48kbitrate-mono-mp3`, Rest API, sha256 text deduplication.
- Azure F0 monthly usage 2026-12: **12,338 → 41,133 characters
  (+28,795 total generated across both passes)**; remaining 458,867 of
  500,000; **incremental Azure monetary cost: $0.00** inside F0 free tier
  (compute/API time and storage bytes reported above; key never logged).

## 5. Browser, mobile and integration verification

### Automated validation

`python3 tools/validate_mandarin_lesson.py --course mandarin/course-intermediate-preview.json`
returns **`MANDARIN_VALIDATION_OK`** and the builder wrote
`mandarin/intermediate/validation-report.json`:

- `MANDARIN_BUILD_OK: /var/tmp/glon-fsi-mandarin-01-preview
  build=20261217-mandarin-intermediate-02 lessons=48 cards=1862 targets=404
  shared_audio=1196 narration_segments=3977 mandarin_clips=1335 missing=0`.
- Combined card kinds: 269 explain, 406 introduce, 27 listen, 1,129 recall,
  27 build, 4 review (intermediate-only: 255 explain, 358 introduce, 1,077
  recall, 12 build). Intermediate target expressions 358; beginner preserved
  targets 46 (combined 404).
- All 1,862 cards have ordered narration; sidecar `bundleHash` matches
  deploy-meta for all 48 lessons; all target/lexicon audio texts match the
  shared manifest; no missing audio files; declared missing/relinked
  prototype items are preserved explicitly.

### Public browser/audio acceptance

`tools/test_mandarin_intermediate_course.js` returned
**`MANDARIN_INTERMEDIATE_COURSE_ACCEPT_OK`** on trusted HTTPS
`https://preview.canto.tungjung.nz/experimental/mandarin-01` with
`fixture: false` (results in
`docs/design/mandarin-intermediate-02/browser-test-results.json`):

- API/audio: 48 lessons, 7 units, 2 main units, 1,862 cards, 2,531 manifest
  entries (1,196 shared Cantonese + 1,335 Mandarin narration); all **2,531
  audio URLs returned HTTP 200** with expected content types; all 48
  narration sidecars and bundles returned HTTP 200; 2,995 Mandarin segments /
  982 Cantonese segments; 1,335 unique Mandarin clips / 702 unique Cantonese
  clips; max 8 segments/card; no English voices or `en` segments; all Mandarin
  narration constraints, provenance, hashes and byte sizes verified.
- Desktop 1280×900: main-1 lists exactly the four beginner lessons; main-2
  clearly titled “中级粤语（FSI 第25–30课）” lists all 44 intermediate lessons
  across the six FSI chapter blocks; one representative lesson from each
  chapter opens with Chinese goals/narration bar; the preserved prototype
  lesson completes all 61 cards (4 builds, 27 recalls, 14 introduces,
  16 explains; independent Cantonese replay on card 3; 34 SRS items); new
  lesson `mandarin-intermediate-26-day-01` completes all 44 cards (1 build,
  24 recalls, 8 introduces, 11 explains; vocabulary-first card 2 `介紹信`;
  independent Cantonese replay; 29 SRS items); English seeded progress
  preserved and no cross-course SRS keys; all four beginner lessons open at
  card 1/40; zero console/page errors or failed requests.
- Mobile 390×844: no horizontal overflow on beginner/intermediate home,
  new intermediate lesson or evaluation page; new lesson card 2 shows
  `介紹信` with Jyutping, independent Cantonese replay requests only target
  audio (zero `nar-zh-*`), word popover works; questionnaire renders bilingual
  labels, has no name/email/account/phone/password inputs, generates local
  JSON summary with all nine response groups, and enables download/copy/print.
- Service worker: registered at `/experimental/mandarin-01/` with new cache
  `glon-path-experimental_mandarin-01-20261217-mandarin-intermediate-02`.
- Preview mutable-inode isolation (`scripts/glon_mutable_isolation.py check`
  against vocabulary and Pilot-12 previews): **problems: []**, 168 mutable
  independent files, 3,308 immutable entries (1,972 shared), no mutable
  symlinks.

### Preserved Pilot-12/frozen checks

- `git status` candidate overlay unchanged; `docs/design/class-enrolment-01/candidate/SHA256SUMS`
  verifies all overlay files (`sha256sum -c` exit 0).
- `./check-frozen-s1.sh` — `OK: S1 substrate frozen ... all frozen files unchanged`.
- Default four-lesson `build_mandarin_edition.py --web-root
  /var/tmp/glon-class-enrolment-01-preview/web --validate-only` —
  `MANDARIN_EDITION_VALIDATION_OK: lessons=4 cards=160 manifest=253`.
- Optional combined-course edition validation with `--course
  mandarin/course-intermediate-preview.json` reports one expected deployment
  prerequisite: the target Pilot-12 preview web root does not yet contain the
  verified shared clip `fsi25c-s-7eb64cceb6.wav` (present in the shared
  vocabulary baseline and used by the preserved prototype). The accepted
  Pilot-12 preview tree was left untouched; see §8 for the deployment step.
  Its pre-existing tutorial evidence/image drift relative to the candidate
  overlay was also left untouched; candidate SHA integrity, isolation and
  frozen S1 checks passed.

## 6. Incremental storage and disk consumption

Storage measured 2026-12-17 (before rebuilding the existing preview tree
in place; no new deployment/backup/worktree was created):

- Incremental repository content: 1,082 new intermediate narration MP3s
  (40,230,576 B; intermediate `audio/narration/` now 45,079,488 B / 1,163
  files including preserved prototype 81), 43 new lesson bundles + prototype
  (582 KB including metadata), 43 new selection JSONs (~443 KB), 44 translation
  records (~489 KB), narration sidecars/manifest (~1.78 MB including the 48
  sidecars and generation reports), evaluation page 21 KB, and new tools/tests.
  The 21 orphaned first-pass wording MP3s (1,139,616 B) were removed from
  source and preview before final commit.
- Preview `/var/tmp/glon-fsi-mandarin-01-preview`: **independent files
  61,015,534 B / 1,504 files** (before: 15,591,825 B / 292 files) =
  **+45,423,709 B (~43.32 MiB) incremental independent data**, comprising
  54,719,568 B combined Mandarin narration (incremental narration vs prior
  preview: 40,230,576 B / ~38.37 MiB) plus metadata/shell; immutable shared
  entries 3,308 / 164,947,694 B represented by 1,972 hardlinks to the
  vocabulary/Pilot-12 baselines (including 1,196 shared Cantonese recordings),
  adding directory entries but no duplicated audio data blocks. `du -sk` of
  the preview root is 227,684 KiB (~222 MiB) counting its hardlink entries.
- Filesystem before/after: `df -h /` = 25G used / 40G (66%), 13G available
  both before and after; `df -h /tmp` = 224M / 987M (23%) both before and
  after. The isolated preview tree was replaced atomically by the builder;
  no production/accounts database, root Caddy config or service was changed.

## 7. Outstanding teacher-review / pronunciation requirements

**No native-speaker sign-off or Cantonese approval is claimed.** Before
student pilot deployment or use beyond evaluation, a Mandarin and Cantonese
teacher must review/record:

1. **Mandarin pedagogy and language** — all new Simplified-Chinese
   explanations, prompts, glosses, vocabulary usage notes, Mandarin–Cantonese
   comparisons and Mandarin narration scripts; the 43 new lessons and the
   preserved prototype explanations; source-era/frequency choices and the
   automatic vocabulary selection (8 items per new lesson) need teacher
   confirmation for naturalness, accuracy and level.
2. **Cantonese recordings** — 1,196 shared Cantonese audio
   resources are referenced across the combined preview and retain prototype
   provenance `approved: false` in the shared manifest. They include the
   prototype lesson's 79 shared ids and additional shared recordings used by
   FSI 26–30. No sharing is treated as approval; the teacher must review or
   replace them through the existing teacher recording/pronunciation-review
   workflow. No new Cantonese recordings were generated by this milestone.
3. **Specific pronunciation/vocabulary flags from the existing intermediate
   conversions** — these remain relevant to the reused shared Cantonese
   recordings and must be confirmed by a Cantonese teacher:
   - FSI 25: reduplicated adjective tone changes (`餓餓哋 ngo6 ngo2 dei2`,
     `凍凍哋 dung3 dung2 dei2`, `辣辣哋 laat6 laat2 dei2`,
     `重重哋 cung5 cung2 dei2`), `咁` as gam2 (manner/such/then) vs gam3
     (degree), `咯/囉` lo3 vs lo1, `添`/`仲以為…添`, naturalness of
     `好 + verb + 啦`; old form `唔畢得業` vs modern `畢唔到業` and dated
     `工人` vs `家傭`.
   - FSI 26: `咁` gam2/gam3 contrasts, `身份證 san1 fan2 zing3`,
     VO-`嘅` occupations and optional `係`, `冇所謂嘅` vs `是但啦`,
     `緊` inside directional compounds (`嚟緊`, `落緊嚟`, `返緊去`),
     `邋遢`, `辣撻`, `皺`, `熨`, `攞`, `山頂`, `湊仔婆`, and
     `-hah`/`-gan` usage.
   - FSI 27: `咁` gam2/gam3 and `囉噃 lo1 bo3`, `中文 zung1 man2`,
     `有啲` in object position, `好似…一樣/咁`, `分別`/`啲聲好似電話響咁`,
     and source terms such as `國語`/`打字機`/`收音機`.
   - FSI 28: `只要…就`, `一…就`, `將 O V`, `除咗…之外`, `除非…先`,
     `不如…啦`, `問 man6`, `身份證 san1 fan2 zing3`, `圖章`, `鎖匙`,
     `櫃桶`, and source-era `電報`/`長途電話`.
   - FSI 29: passive `俾`, `要 + person + verb`, `吖嘛`, `撞親 + body
     part`, `喺 X 同 Y 之間`, `離 X`, `近` vs `近住`, `好返`,
     `仲未`, `收尾`, `初初`, `燙黃`, `圖章`/`鎖匙`/`櫃桶`.
   - FSI 30: `越嚟越`, `越 V 越 Adj`, `約/約好`, `對 + object +
     adjective`, `連埋`/`連 X 都`, `㗎喇噃`, `啫…都係`, and dated
     vocabulary `打字機`/`收音機`/`麻雀`/`一竅不通`.
   - All 43 newly generated lessons' selected vocabulary and any new
     Mandarin narration on Cantonese examples; all Mandarin narration clips
     are new Azure TTS `approved: false` and need naturalness review.
4. **Prototype explicit limits** — two phrase build cards (`雖然眼瞓`,
   `但係瞓唔著`) still have no isolated Cantonese recording and remain
   declared; eight gloss-only words (`勤力`, `讀書`, `畢唔到業`, `結咗婚`,
   `好多`, `怕`, `每晚`, `三年`) still have no isolated word audio and remain
   declared; `瞓唔著` still uses the existing shared clip whose manifest text
   is `瞓唔着` via declared `audioRelink`. Confirm these omissions/relinks or
   record them through the teacher workflow.
5. **Student evaluation** — collect the questionnaire feedback before student
   pilot deployment; do not treat the class preview as a production course.
   The existing four beginner lessons' review requirements remain unchanged.

## 8. Remaining requirements for student pilot deployment

1. **Operator-approved deployment only**: the isolated preview is fully
   verified; production/live deployment requires explicit operator approval
   and the standing release policy (`docs/GLON-LANGUAGES-RELEASE-POLICY.md`).
2. **Teacher review and audio approval**: complete native-speaker review of
   Mandarin explanations/narration and Cantonese pronunciation/recordings;
   approve or replace shared prototype audio (including the flagged items
   above) and confirm declared missing/relinked prototype items.
3. **Pilot-12 edition installation**: publish/install the one additional
   verified shared Cantonese clip `fsi25c-s-7eb64cceb6.wav` (and its manifest
   entry from `/var/tmp/glon-fsi-vocab-01-preview`) into the target English
   web root shared audio, then install the expanded Mandarin edition content
   into the accepted Pilot-12 candidate/preview through the existing edition
   builder/deploy flow (`build_mandarin_edition.py --course
   mandarin/course-intermediate-preview.json`). The course ID, lesson IDs,
   progress/SRS keys and service-worker isolation contract are preserved; no
   new database or auth service is needed. Grant the student supplementary
   access to `/courses/mandarin/` through the existing teacher dashboard
   while the student keeps the English primary class; verify sync of separate
   Mandarin and English progress on the student's devices before wider use.
4. **Operational checks**: run the existing Pilot-12 acceptance checks after
   any operator-approved deployment; keep the accepted candidate and database
   backups unchanged until that approved deployment.

## 9. Reproduce and files

- Combined preview manifest:
  `integrations/glon-languages-card-lessons/mandarin/course-intermediate-preview.json`
- Intermediate course manifest:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/course.json`
- Lessons/selections/narration/audio:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/`
- Translation source records and schema:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/translations/`
- Evaluation questionnaire:
  `integrations/glon-languages-card-lessons/mandarin/evaluation/index.html`
- Tools:
  `integrations/glon-languages-card-lessons/tools/build_mandarin_intermediate_expansion.py`,
  `make_mandarin_narration.py`, `validate_mandarin_lesson.py`,
  `build_mandarin_preview.py`, `build_mandarin_edition.py`,
  `test_mandarin_intermediate_course.js`
- Validation report:
  `integrations/glon-languages-card-lessons/mandarin/intermediate/validation-report.json`
- Evidence:
  `docs/design/mandarin-intermediate-02/browser-test-results.json` and PNG
  screenshots.
- OpenViking record:
  `viking://resources/glon-languages/gl-languages-mandarin-intermediate-02.md`.
- Git: content commit `87236fd` on branch `mandarin-intermediate-02`; prototype
  import base commit `022ba84` (`1fbe9a3` replayed onto `34fb31b`).
