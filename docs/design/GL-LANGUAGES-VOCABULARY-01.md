# GL-LANGUAGES-VOCABULARY-01 — vocabulary pre-teaching prototype

> See `GL-LANGUAGES-VOCABULARY-01A.md` for the teacher-evaluation access URL,
> direct lesson links, missing-audio word table, track-switch UX and the
> sectional-loading investigation.

Date: 2026-12-14
Branch: `vocabulary-01` (unmerged prototype)
Scope: preview-only evaluation lesson for Graham/teacher; accepted pilot-10
classroom/database, shared preview (`20261210-player-ux-02` on 9466) and the
Glon runtime were not modified.

## 1. Purpose

Test a vocabulary-first lesson shape for Glon Languages using one complete
upper-intermediate lesson:

- `fsi-original-25-day-01` — FSI Lesson 25 Session 1, “Although… still…”
  (28 original sentence cards, previously with no `introduce` cards).

The prototype delivers:

1. deterministic extraction of candidate new vocabulary against the
   prerequisite curriculum;
2. a teacher-curated vocabulary set with independent word audio, Traditional
   Chinese, Jyutping and English;
3. immediate recognition and recall before the words appear in sentences;
4. progressive word-to-phrase-to-sentence construction;
5. individual vocabulary review cards and existing SRS integration;
6. a normal track teaching all selected words and a fast track skipping familiar
   words, sharing one curriculum lesson id, word identifiers and sentence
   content;
7. on-demand word practice from any word in a sentence/build card;
8. preservation of existing learner progress and profile isolation.

## 2. Findings from the existing player and lesson format

Before changing software, the existing preview release
`/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02` and its ordered-card
engine were inspected:

- `bundles/cards/card-engine.glon` already renders `introduce`, `listen`,
  `recall`, `explain`, `build`, `character` and `review` cards.
- `student/app.js` parses those card types, resolves lexicon tokens, loads
  narration and prompt-role sidecars, and handles lesson opening.
- `completeLesson()` enrolls a completed lesson's tokens into SRS
  (`reading`, `listening`, `recall`); `reconcileReviewEnrollment()` adds
  missing lexicon entries for completed lessons.
- The review view already produces individual reading, listening and recall
  cards for course-scoped lexicon items, including word audio controls.
- `host.js` already resolves word-level lexicon spans and shows a word popover
  with audio and character stroke order.

What did **not** exist in the preview copy:

- a normal/fast track selector;
- an on-demand **practice** action in the word popover (it only had lookup,
  audio and stroke-order controls);
- a `tracks` mapping for a curriculum lesson to two content bundles.

The lesson format therefore needed no new card type or runtime change. Content
was built with existing cards; only small preview-copy player changes were
needed.

## 3. Vocabulary extraction and selection

### Extractor

`integrations/glon-languages-card-lessons/tools/extract_vocabulary.py` reads the
ordered curriculum, lesson `.glon` bundles, shared lexicon and audio manifest.
A candidate is a lexicon word/phrase occurring in the lesson that has not
occurred in an earlier curriculum lesson. Output is advisory; a teacher/author
selects the taught set.

For `fsi-original-25-day-01` it found:

- 25 prior lessons / 118 known lexicon words;
- 31 new-to-foundation candidates;
- 19 familiar candidates already seen earlier.

Full output: `integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-extraction.json`.

### Curated selection

Selection record:
`integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-selection.json`.

**Core words (10, taught in both tracks):**

| Word | Jyutping | English | Audio resource |
|---|---|---|---|
| 雖然 | seoi1 jin4 | although | `word-seoi1-jin4` |
| 但係 | daan6 hai6 | but | `word-daan6-hai6` |
| 眼瞓 | ngaan5 fan3 | sleepy | `word-ngaan5-fan3` |
| 瞓唔著 | fan3 m4 zoek6 | cannot sleep | `word-fan3-m4-zoek6` (relinked) |
| 仲係 | zung6 hai6 | still | `word-zung6-hai6` |
| 有時 | jau5 si4 | sometimes | `word-jau5-si4` |
| 練習 | lin6 zaap6 | to practise | `word-lin6-zaap6` |
| 唔舒服 | m4 syu1 fuk6 | unwell | `word-m4-syu1-fuk6` |
| 兩年 | loeng5 nin4 | two years | `word-loeng5-nin4` |
| 女朋友 | neoi5 pang4 jau5 | girlfriend | `word-neoi5-pang4-jau5` |

**Familiar/skippable words (4, taught in normal, skipped in fast):**

| Word | Jyutping | English | Audio resource |
|---|---|---|---|
| 忙 | mong4 | busy | `word-mong4` |
| 每日 | mui5 jat6 | every day | `word-mui5-jat6` |
| 返工 | faan1 gung1 | go to work | `word-faan1-gung1` |
| 學 | hok6 | to learn | `word-hok6` |

**Audio relink:** the lexicon entry `w:瞓唔著` had no audio link, while the
existing audio manifest contains `word-fan3-m4-zoek6` for the source form
`瞓唔着`. The preview lexicon copy links the entry to that clip; the test
observed the browser request
`/audio/word-fan3-m4-zoek6.wav?v=2026-12-08T11:11:36Z`.

**Gloss-only bank (8 items, no approved/available word audio in this preview):**
勤力 (kan4 lik6), 讀書 (duk6 syu1), 畢唔到業 (bat6 m4 dou2 jip6), 結咗婚
(git3 zo2 fan1), 好多 (hou2 do1), 怕 (paa3), 每晚 (mui5 maan5), 三年
(saam1 nin4). They appear in one concise explanation card so they are not
silently omitted, but they are not presented as audio-backed practice cards.

## 4. Lesson structure

`tools/build_vocabulary_preview.py` preserves the 28 original sentence cards
verbatim and inserts vocabulary/constructive cards before them. It generates:

- normal bundle: `fsi-original-25-day-01.glon`, content id
  `fsi-original-25-day-01`, 61 cards;
- fast bundle: `fsi-original-25-day-01-fast.glon`, content id
  `fsi-original-25-day-01-fast`, 53 cards.

Both share:

- curriculum entry id `fsi-original-25-day-01` (with
  `tracks: {normal, fast}`);
- the same word `lexId`s (`w:雖然`, …) and course-scoped SRS keys
  (`cantonese-foundations:lex:w:…`);
- the same original sentence cards, narration audio and prompt roles.

Sequence (normal):

1. Original opening explanation and narration (card 1).
2. Short orientation: “New words first: listen and repeat, then recall each
   word before the sentences.”
3. For each of the 14 words: `introduce` (Traditional word + English gloss +
   independent word audio + lexicon-supplied Jyutping), then `recall`
   (English cue, spoken production, reveal Traditional + Jyutping + English +
   audio).
4. Gloss-only bank explanation.
5. Two word-level construction cards: `雖然 + 眼瞓` → 雖然眼瞓 and
   `但係 + 瞓唔著` → 但係瞓唔著.
6. Original lesson cards (sentence explanation, build, recall, substitution)
   with narration and prompt roles remapped by card index. One extra
   full-sentence `build` card follows the original Drill 12 first-pair
   explanation, reusing existing sentence audio `fsi25c-s-dea42b52a8`.

Fast track keeps the same sequence for only the core 10 words (20 word cards)
and omits the four familiar word intro/recall pairs. It otherwise uses the same
sentence content and shared identifiers.

Narration sidecars (`narration/`) and prompt-role sidecars (`prompt-roles/`)
were regenerated for both content ids with the new 1-based slide numbers and
matching FNV-1a `bundleHash` values. The preview lexicon copy received
word-level alignment for every target-bearing card of both content ids; the
repository stores the alignment in `vocabulary/lexicon-alignment.json`.

### Loader-budget note

The initial design used three cards per word (`introduce` + `listen` + `recall`).
The preview WASM `glon_load` rejected the 78-card normal bundle (`rc=-2`,
parse `too_large`) because the bundle exceeded the fixed code-cell budget;
the 63-card fast bundle loaded. To stay within the preview-only constraint the
prototype uses two cards per word (`introduce` + `recall`): `introduce` is the
audio/text recognition step and `recall` is the production step. A separate
blind `listen` card would require raising the bundle capacity/loader profile or
splitting content, which is a runtime/capacity change deliberately not made
here.

## 5. Preview-only player changes

All player changes are in the isolated copy
`/var/tmp/glon-fsi-vocab-01-preview`, recorded as
`integrations/glon-languages-card-lessons/vocabulary/player-vocab-01.patch`
(`a/web/...` paths; apply from release root with `patch -p2`):

- `student/index.html`, `student/style.css`: “Lesson track” selector with
  `normal` and `fast`, persisted in localStorage `glon-vocab-track`.
- `student/app.js`:
  - `trackInfo(les)` selects bundle/content id from `curriculum.json`
    `lesson.tracks` while parent progress/SRS continue to use `les.id`;
  - narration/prompt-role loading and iframe `lessonId` use the selected
    content id (`fsi-original-25-day-01` or `fsi-original-25-day-01-fast`), so
    host lexicon alignment and sidecars match the bundle;
  - track selector event updates status text and reloads track choice.
- `host.js`:
  - word popover gains a `Practice` button;
  - practice panel shows only the English cue and word audio, with “Show
    answer” revealing Traditional Chinese, Jyutping, English and audio;
    “Practice again” resets the recall attempt;
  - works from sentence/build cards wherever word-level lexicon alignment
    exists.
- `bundles/cards/card-engine.glon`: `introduce` label “New expression” →
  “New word”.
- Preview copy version bumped to `20261214-vocab-01` across versioned files so
  service-worker caches do not mask changes.

## 6. Teaching methodology

The full methodology is also recorded in OpenViking at
`viking://resources/glon-languages/gl-languages-vocabulary-01.md`.

1. **Select from evidence.** Extract known/new candidates against all prior
   curriculum lessons, then have the teacher/author separate core new words,
   familiar skippable words and words needing audio work. Do not teach a word
   silently without its pronunciation or audio.
2. **Vocabulary before sentences.** Begin with a short orientation, then
   introduce each target with independent audio + written form + Jyutping +
   English (recognition), followed immediately by an English-cued spoken
   production attempt and reveal (recall). Production precedes seeing the word
   in a full sentence.
3. **Two tracks, one curriculum.** Normal teaches core + familiar words; fast
   teaches only core words. Both use the same lesson id, lexIds, sentence
   cards, narration and progress record. Fast is a pacing choice, not a
   separate course or separate memory item.
4. **Progressive construction.** Move from single words to two-word phrase
   builds with word tiles, then to original full-sentence builds, recalls and
   substitution drills. Every target word is aligned to the shared lexicon so
   learners can tap it during sentence work.
5. **On-demand practice in context.** During sentence/build cards, the word
   popover offers a recall micro-card (English → speak → reveal), plus audio
   and stroke order. This lets a learner practise a word without leaving the
   sentence exercise or changing lesson position.
6. **Immediate SRS, individual review cards.** `introduce`/`recall` tokens
   enroll the shared course word key in reading, listening and recall
   modalities on lesson completion. The existing review queue presents
   individual word cards (read → answer; listen with word audio; English cue →
   recall), alongside preserved prior items.
7. **Preserve progress and isolation.** Lesson progress remains keyed by
   `fsi-original-25-day-01`, shared across tracks. Existing unrelated progress
   and SRS items are untouched; other learner profiles remain separate.

## 7. Verification evidence

Test script:
`integrations/glon-languages-card-lessons/tools/test_vocabulary_preview.js`
(Playwright, Chromium headless, `https://127.0.0.1:9481` with `canto:test`).

Run result on 2026-12-14: `VOCAB_ACCEPT_OK`, no console errors/warnings.

Observed checks:

- normal track totals 61 cards; fast track totals 53 cards;
- normal teaches all 14 words and includes familiar 忙/每日/返工/學;
- fast teaches all 10 core words and skips the familiar word cards, while using
  the same sentence content;
- `雖然` intro and recall show Traditional + Jyutping + English +
  `word-seoi1-jin4`;
- `瞓唔著` shows `fan3 m4 zoek6` and clicking Listen requests
  `/audio/word-fan3-m4-zoek6.wav?v=2026-12-08T11:11:36Z`;
- build-card answer has word-level `data-lex-id="w:雖然"`; popping the word
  shows its popover and a Practice button; Practice hides the answer, then
  Show answer reveals 雖然 / `seoi1 jin4` / although;
- completing normal marks `fsi-original-25-day-01` completed, preserves
  unrelated seeded progress (`fsi-original-01-day-01`, `notes: preserve-me`)
  and existing SRS item, and enrolls 14 words × reading/listening/recall;
- review shows reading, listening and recall cards for 雖然 with word audio;
- completing fast keeps the same shared lesson progress key (no
  `fsi-original-25-day-01-fast` progress key) and preserves unrelated progress;
- a second learner profile has no items/progress while the first profile's
  completion remains intact;
- both sidecars match their bundles (`30de0ca5` normal, `ebb0c2d8` fast) and
  no narration-sidecar warnings were logged.

Screenshots saved in `docs/design/vocabulary-01/`:

- `normal-on-demand-practice.png`
- `normal-complete.png`
- `review.png`

Preview instance: `/var/tmp/glon-fsi-vocab-01-preview`, Caddy bound to
`127.0.0.1:9481`, PID recorded at `/tmp/glon-vocab-caddy.pid`. Shared preview
on 9466 and pilot-10 services on 9470/9476 were checked and left untouched.
The prototype is intentionally unmerged and disposable; stop it with the PID
in `/tmp/glon-vocab-caddy.pid` when review ends.

## 8. Teacher review notes and follow-ups

Graham/teacher review on the preview instance:

1. Is the 14-word normal selection and 4-word familiar skip set right for FSI
   25 Session 1?
2. Does the `introduce` → `recall` rhythm fit the class, given the preview
   loader-budget limitation on a separate `listen` card?
3. Are the two phrase builds and extra full-sentence build placed usefully?
4. Should the 8 gloss-only words remain a read-only bank until audio is
   approved/recorded, or be excluded until audio exists?
5. Only after this lesson is accepted should the remaining upper-intermediate
   lessons be converted with the same extractor/builder and shared identifiers.
