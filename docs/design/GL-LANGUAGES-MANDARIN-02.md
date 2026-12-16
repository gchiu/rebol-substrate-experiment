# GL-LANGUAGES-MANDARIN-02 — three further Cantonese lessons for Mandarin speakers

Date: 2026-12-16
Branch: `mandarin-01`
Build: `20261216-mandarin-02`
Preview root: `/var/tmp/glon-fsi-mandarin-01-preview` (updated in place)
Public URL: `https://preview.canto.tungjung.nz/experimental/mandarin-01/`
trusted HTTPS 443, redirects to `/student/`.

Status: **experimental four-lesson preview delivered and verified on the public
trusted URL.** No live English course, production accounts, runtime, frozen S1,
shared preview, vocabulary preview, root Caddy configuration or database was
changed.

## 1. Scope and preserved architecture

This milestone adds lessons 2–4 to the existing Mandarin edition of the
40-card Cantonese course. The accepted 01/01A architecture is preserved:

- Mandarin instructional narration voice `zh-CN-XiaoxiaoNeural`, rate `-5%`,
  locale `zh-CN`, output `audio-24khz-48kbitrate-mono-mp3`, generated through
  the existing Azure REST pipeline and deduplicated by `sha256(text)` prefix.
- Ordered `narrate` directives stripped before the Glon runtime sees each
  bundle, with a bundle-hash-validated sidecar per lesson under `narration/`.
- Mandarin `zh` instruction segments mixed with reused Cantonese `yue` target
  segments; no new Cantonese recordings were generated.
- Existing player narration queue/preload/replay/answer-concealment/reveal
  handling, speed control (`1×`, `0.75×`, `0.5×`), separated preferences
  (`普通话讲解` / `粤语示范`), independent target-only replay (`↺ 重听粤语`),
  Simplified-Chinese UI overlay and path-scoped storage/service-worker audio
  cache for `/experimental/mandarin-01/`.
- Course id remains `yue-for-mandarin-01`; each lesson has its own stable
  lesson/bundle id and bundle hash. Shared Cantonese WAVs remain read-only
  symlinks into `/var/tmp/glon-fsi-vocab-01-preview/audio/`.

Course manifest:
`integrations/glon-languages-card-lessons/mandarin/course.json`.

## 2. Lessons, vocabulary and cumulative review

All four lessons are 40 cards, use vocabulary-first sequencing (introduce /
listen / recall new words before sentence work), include vocabulary audio,
recall with answer concealed until reveal, build-card sentence construction
and substitution variants, and end with a review card. Each new lesson also
contains cumulative review cards that target prior-lesson expressions and
resolve to the existing shared Cantonese recordings.

| Lesson | Title | Cards | Targets | Substitution variants | Build cards | Aligned target slides | Bundle hash | Source SHA-256 |
|---|---|---:|---:|---:|---:|---:|---|---|
| `mandarin-01-day-01` | 第一课：问候和自我介绍 | 40 | 12 | 3 | 3 | 35 | `db74ac31` | `e9c49fbfb220bee089860beffedf533d0bdf39c88ef4a4f65ae8be64ab7c2751` |
| `mandarin-02-day-01` | 第二课：姓氏与住处 | 40 | 12 | 5 | 4 | 35 | `de9876fd` | `1324e149ce404bf6e7ca18e507c866931f3914383f7c0061f919925ea4f09ef7` |
| `mandarin-03-day-01` | 第三课：称呼与道歉 | 40 | 12 | 4 | 4 | 36 | `fb060219` | `07a3d9dd6d4afc5617f2738153850aac709660ade9b0348a506d311eab2bd101` |
| `mandarin-04-day-01` | 第四课：请求重复与表达能力 | 40 | 10 | 4 | 4 | 36 | `88dc1caf` | `3cd76b78c3fea75f91dd6322f8b20ab4734dbda59818d0883d7e2572f5727591` |

Course totals: 160 cards (14 `explain`, 48 `introduce`, 27 `listen`,
52 `recall`, 15 `build`, 4 `review`), 46 target expressions, 16 substitution
variants, 80 merged lexicon entries and 142 aligned target-bearing slides.

### Lesson 2 — 姓氏与住处 (`mandarin-02-day-01`)

- New vocabulary: `姓`, `住`, `喺`, `陳`, `黃`, `奧克蘭`, `惠靈頓`, `住喺`,
  plus sentence targets `你姓咩呀？`, `我姓陳。`, `你住喺邊度呀？`,
  `我住喺奧克蘭。`.
- Sentence work contrasts `係` (“是”) and `喺` (“在”), asks and answers
  surnames, asks and answers where someone lives, uses `佢` for he/she/it,
  and substitutes `惠靈頓` for `奧克蘭`.
- Cumulative review reuses first-lesson `你好`, `早晨` and `唔該` audio.
- All 14 required shared audio resources exist in the shared manifest.

### Lesson 3 — 称呼与道歉 (`mandarin-03-day-01`)

- New vocabulary: `先生`, `小姐`, `太太`, `陳先生`, `陳小姐`, `李太`,
  `對唔住`, `唔緊要`, plus sentence targets `陳先生，你好。`, `李太，早晨。`,
  `我係陳小姐。`, `對唔住，我唔係李太。`.
- Teaches surname + polite title order, gendered/marital title distinctions,
  apologising, accepting an apology, and correcting a mistaken identity.
- Substitution/review includes `我唔係李太，我姓陳。`, `對唔住，陳先生。`
  and cumulative review of lesson 2 `你住喺邊度呀？` and lesson 1
  `你叫咩名呀？`.
- All 14 required shared audio resources exist in the shared manifest.

### Lesson 4 — 请求重复与表达能力 (`mandarin-04-day-01`)

- New vocabulary: `再講一次`, `講慢啲`, `識講`, `唔識`, `聽得明`, plus
  sentence targets `唔該再講一次。`, `唔該講慢啲。`, `我唔識講廣東話。`,
  `我識講廣東話。`, `我聽得明。`.
- Teaches polite requests (`唔該 + request`), repairing communication
  breakdowns, saying whether one can speak Cantonese, and whether one can
  understand.
- Cumulative review includes `我識講少少廣東話。`, `你識唔識講廣東話呀？`,
  `我聽唔明。` and lesson 3 `對唔住，陳先生。`.
- All 10 required shared audio resources exist in the shared manifest.

Native-speaker pedagogical review remains required for all Simplified-Chinese
explanations, Mandarin–Cantonese usage/tone comparisons, Jyutping readings and
the naturalness of all recordings. No native-speaker sign-off is claimed here.

## 3. Identifiers, SRS and course separation

- Stable course id: `yue-for-mandarin-01` (unchanged).
- Stable lesson/bundle ids: `mandarin-01-day-01` through
  `mandarin-04-day-01`; bundle hashes are `db74ac31`, `de9876fd`, `fb060219`,
  `88dc1caf` and are validated against each lesson's narration sidecar.
- SRS item keys remain `yue-for-mandarin-01:lex:<lexId>` (and existing
  expression/grammar keys under the same course namespace), distinct from
  `cantonese-foundations:*`. Browser test completed lessons 2–4 in one scoped
  profile, observed separate `lessonProgress` entries for each lesson and 89
  course-scoped SRS keys including new-lesson keys
  `yue-for-mandarin-01:lex:w:姓`,
  `yue-for-mandarin-01:lex:w:你姓咩呀？`,
  `yue-for-mandarin-01:lex:w:我住喺奧克蘭。`,
  `yue-for-mandarin-01:lex:w:陳先生`,
  `yue-for-mandarin-01:lex:w:對唔住`,
  `yue-for-mandarin-01:lex:w:對唔住，我唔係李太。`,
  `yue-for-mandarin-01:lex:w:再講一次`,
  `yue-for-mandarin-01:lex:w:我唔識講廣東話。` and
  `yue-for-mandarin-01:lex:w:我聽得明。`.
- Path-scoped browser storage prefix remains
  `glon-scope:experimental_mandarin-01:`, separate from the shared preview and
  vocabulary preview.
- No account/SQLite schema or production DB changes were made; the live
  accounts side remains untouched and the enrolment design is a separate
  proposal (`docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01-PROPOSAL.md`).

## 4. Narration validation and audio reuse

Tools updated:

- `tools/build_mandarin_preview.py`: course-mode manifest loading, merged
  course lexicon/char glosses, per-lesson bundle/narration derivation and
  course-level preview/report output; fail-fast validation across all lessons.
- `tools/validate_mandarin_lesson.py`: validates all four lessons and emits
  combined counts.
- `tools/make_mandarin_narration.py`: discovers every lesson in `course.json`,
  reuses existing clips by dedupe/audit, synthesizes only missing `zh:` clips
  and reports per-lesson/incremental generation metrics.

Final validation report:
`integrations/glon-languages-card-lessons/mandarin/validation-report.json`.
Result: `MANDARIN_VALIDATION_OK` / `MANDARIN_BUILD_OK`:

- 4 lessons, 160 cards, 46 targets, 80 lexicon entries, 142 aligned slides,
  80 required shared audio resources, 80 linked, **0 missing**.
- 160/160 cards narrated; 311 ordered segments = **228 Mandarin `zh`** +
  **83 Cantonese `yue`**; max 8 segments per card.
- 173 unique generated Mandarin MP3 clips, 53 unique reused Cantonese target
  clips; 253 manifest entries (80 shared + 173 Mandarin narration).
- Every `zh` segment has no Latin/digits, no Cantonese target expression of
  two or more characters, no Cantonese-specific characters, and a matching
  `zh-CN-XiaoxiaoNeural` manifest entry with `lang: zh`, `rate: -5%`,
  `provider: azure`, `kind: narration`, matching text hash, file size and
  on-disk MP3. Single-character target vocabulary is allowed in Mandarin
  explanations where it is standard shared Chinese orthography; the
  Cantonese-only character check still applies.
- Every `yue` segment resolves to exactly one existing shared
  `zh-HK-WanLungNeural` recording with exact text match; no new Cantonese
  audio was generated; zero unintended English narration segments and zero
  Mandarin pronunciations of Cantonese target expressions.

## 5. Audio generation and incremental cost/storage

Generation report:
`integrations/glon-languages-card-lessons/mandarin/narration/generation-report.json`
(2026-12-16). Accepted voice/rate/format and F0 free tier; key never logged.

| Metric | Incremental 02 generation | Cumulative course |
|---|---:|---:|
| Mandarin clips | 123 new clips (50 existing reused) | 173 |
| Mandarin requests | 123 | 173 |
| Unique characters synthesized | 5,012 | 7,114 |
| Mandarin MP3 bytes | 6,836,976 (~6.52 MiB) | 9,684,432 (~9.24 MiB) |
| Wall time / synthesis time | 158.187 s / 157.947 s | — |
| Azure F0 usage for 2026-12 | 2,995 → 8,007 chars | 500,000 monthly limit |
| Incremental Azure cost | **$0.00** (F0 free tier; 491,993 chars remaining) | — |

Storage (measured after build/tests, 2026-12-16):

- `du -sk /var/tmp/glon-fsi-mandarin-01-preview` = **10,724 KiB** (about
  10.47 MiB; `audio/` 10,112 KiB, `bundles/` 108 KiB, `narration/` 84 KiB,
  `student/` 76 KiB, `lexicon.json` 184 KiB). Before MAR-02 the same preview
  root was 3,392 KiB, so **incremental preview storage ≈ 7,332 KiB
  (~7.16 MiB)** including all new narration MP3s and lesson metadata.
- `df -h /`: 25G used / 40G, 14G available (65%).
- `df -h /tmp`: 209M / 987M (22%).
- No new deployment tree, shared asset copy, font/WASM copy or large scratch
  archive was created; the old preview root was replaced atomically by the
  builder inside `/var/tmp` while retaining the same path.
- Incremental storage is well under the 50 MB target.

## 6. Browser acceptance evidence

Both public-URL suites were run without `GLON_MANDARIN_FIXTURE` against
`https://preview.canto.tungjung.nz/experimental/mandarin-01` with trusted
HTTPS using existing preview credentials:

```sh
env LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  GLON_MANDARIN_EVIDENCE=docs/design/mandarin-02 \
  GLON_MANDARIN_RESULT=docs/design/mandarin-02/browser-test-results.json \
  node integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js

env LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  GLON_MANDARIN_EVIDENCE=docs/design/mandarin-02 \
  GLON_MANDARIN_NARRATION_RESULT=docs/design/mandarin-02/narration-test-results.json \
  node integrations/glon-languages-card-lessons/tools/test_mandarin_narration.js
```

Results (recorded in `docs/design/mandarin-02/browser-test-results.json` and
`narration-test-results.json`):

- `MANDARIN_ACCEPT_OK`, `MANDARIN_NARRATION_ACCEPT_OK`, zero console/page
  errors, `fixture: false`.
- **Desktop 1280×900:**
  - Home lists the four lessons in stable order and all four Simplified
    Chinese lesson titles.
  - Lesson 1 regression walk: 40/40 cards, 35 target-bearing cards, 3 build
    cards, word popover, completion screen, Simplified review UI; existing
    progress/storage isolation checks remain green.
  - Lessons 2–4 full walks (40/40 cards each) in one profile: 12/14/10
    introduce cards, 6/5/8 listen cards, 13/13/14 recall cards, **4 build
    cards assembled correctly in each lesson**, review cards, completion
    screens, all targets/Jyutping/audio IDs checked, all four lesson
    progresses recorded separately, 89 SRS keys, cumulative review audio
    requests for existing `fsi-01-01-1.wav` and `word-m4-goi1.wav`, no
    English course progress created, no `nar-en-*` requests.
  - Narration API audit across all four sidecars/manifest: 160 cards, 311
    segments (228 `zh` + 83 `yue`), 173 unique Mandarin clips, 53 unique
    Cantonese clips, 253 manifest entries; all **226 unique referenced audio
    URLs returned HTTP 200** with expected content types; every sidecar bundle
    hash matches deploy metadata; no English voice anywhere.
  - Desktop narration checks: accepted voice/rate on all new lesson first
    cards, speed `0.75×` applies to live/replayed narration, recall pause
    before reveal, separate reveal answer audio, disabled Mandarin
    instruction still plays Cantonese target, and independent **↺ 重听粤语**
    replay on lessons 2–4 makes no `nar-zh-*` request and plays the existing
    Cantonese word clip (`word-sing3.wav`, `word-cm-120.wav`,
    `word-zoi3-gong2-jat1-ci3.wav`).
- **Mobile 390×844:** four lesson titles on home; no horizontal overflow on
  home, lesson 1 and lesson 2; goals/start visible; lesson 2 card 2 shows
  `姓` / `sing3`; independent Cantonese replay plays `word-sing3.wav`; word
  sheet and dark mode work.
- **Service worker / offline:** registered at the public path scope
  `https://preview.canto.tungjung.nz/experimental/mandarin-01/`. Offline test
  cached shell + narration + Cantonese target audio under
  `glon-path-experimental_mandarin-01-20261216-mandarin-02`; with the browser
  offline, lesson 1 and lesson 2 both replayed cached Mandarin narration via
  `↺ 重听全部` and independent Cantonese audio (`fsi-01-01-1.wav` and
  `word-sing3.wav` respectively) with no failed requests.
- Evidence screenshots: `docs/design/mandarin-02/*.png` (desktop home,
  lesson cards/builds/completion/review/popovers, lesson 2–4 card 2 and
  completion, mobile home, card 2, dark settings, narration and lesson 2).

### Live service and isolation checks

- Public exact URL returned authenticated HTTP 200 over the trusted
  certificate; `/student/curriculum.json` served the four lesson ids and
  `preview.experiment: "GL-LANGUAGES-MANDARIN-02"`.
- Root Caddy `glon-languages-caddy.service` remained `active` with unchanged
  `MainPID=1181096` and `NRestarts=0`; it was not restarted or reloaded for
  this content-only update.
- Loopback/shared listeners unchanged: shared preview `9466` PID `1214254`,
  vocabulary `9481` PID `3214692`, pronunciation API `9482` PID `3209616`,
  Mandarin loopback `9483/9484` PID `3454667`.
- Production `https://learn.tungjung.nz/student/` was not modified; accounts
  DB/WAL/SHM and production staging were not written. The accounts backend
  still hardcodes `cantonese-foundations`; class enrolment is a separate
  proposal only.

## 7. Artefact-retirement policy and follow-up

- This milestone updated the existing preview tree in place; no candidate
  staging tree, new web backup, database backup or experiment worktree was
  created, so no artefact retirement was required.
- Only ephemeral test logs under `/tmp` and existing browser evidence under
  `docs/design/mandarin-02/` were produced; the small logs are not required
  evidence and may be removed under the normal owner-scoped `/tmp` policy.
- Rollback of the preview content is by rebuilding from the previous Git
  commit (`b0bba65` for 01A) with the same builder/preview root; the public
  Caddy route is unchanged.
- Known limits remain: each lesson stays within the parser's 511-cell block
  cap (40 cards per bundle); native pedagogical review is pending; accounts
  cloud sync and teacher-controlled class edition assignment are not yet
  integrated (see the enrolment proposal).

## 8. Reproduce / source files

- Course manifest:
  `integrations/glon-languages-card-lessons/mandarin/course.json`
- Lesson sources:
  `integrations/glon-languages-card-lessons/mandarin/lessons/mandarin-{01,02,03,04}-day-01.glon`
- Metadata/lexicons/alignments/glosses:
  `integrations/glon-languages-card-lessons/mandarin/selection.json`,
  `selection-02.json`, `selection-03.json`, `selection-04.json`
- Narration source clips:
  `integrations/glon-languages-card-lessons/mandarin/audio/narration/`
- Narration manifest/report/sidecars:
  `integrations/glon-languages-card-lessons/mandarin/narration/`
- Validation report:
  `integrations/glon-languages-card-lessons/mandarin/validation-report.json`
- Build/validate/narration/test tools:
  `integrations/glon-languages-card-lessons/tools/{build_mandarin_preview.py,validate_mandarin_lesson.py,make_mandarin_narration.py,test_mandarin_preview.js,test_mandarin_narration.js}`
- Enrolment design proposal:
  `docs/design/GL-LANGUAGES-CLASS-ENROLMENT-01-PROPOSAL.md`
- Prior milestones:
  `docs/design/GL-LANGUAGES-MANDARIN-01.md`,
  `docs/design/GL-LANGUAGES-MANDARIN-01A.md`
