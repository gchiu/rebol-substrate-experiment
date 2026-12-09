# FSI 28 integrity audit — aggregate change from FSI 27 to FSI 28

Date: 2026-12-10
Task: GL-CANTONESE-FSI28-INTEGRITY-01
Status: **findings recorded; no content changed, no deployment made.**

Releases compared:

- `20261210-fsi27-complete-01` — 55 lessons, 1,460 cards
- `20261210-fsi28-complete-01` — 56 lessons, 1,321 cards

Both are retained under `/var/tmp/glon-fsi-preview-releases/`. The active
preview root still points at `20261210-fsi28-complete-01`.

## Short answer

The entire aggregate difference is the **replacement of the earlier
six-session FSI 28 draft (260 cards) by the completed seven-session FSI 28
(121 cards)**. Every other lesson bundle in the two releases is byte-identical.
No file was removed from the release tree: there are **0 removed files**, 132
added files and 15 changed files, and 6 of the changed files differ only in the
build-version string.

## 1. Why the total card count fell from 1,460 to 1,321

The validator counts parser-level cards. Per chapter:

| Chapter | FSI 27 release | FSI 28 release | Delta |
|---|---:|---:|---:|
| fsi-01 | 149 | 149 | 0 |
| fsi-02 | 147 | 147 | 0 |
| fsi-03 | 152 | 152 | 0 |
| fsi-04 | 172 | 172 | 0 |
| fsi-original-16 | 41 | 41 | 0 |
| fsi-original-25 | 190 | 190 | 0 |
| fsi-original-26 | 194 | 194 | 0 |
| fsi-original-27 | 125 | 125 | 0 |
| **fsi-original-28** | **260** | **121** | **−139** |
| narration-pilot-01 | 30 | 30 | 0 |
| **Total** | **1,460** | **1,321** | **−139** |

The old FSI 28 draft used the earlier authoring shape: every sentence was
presented as a separate `introduce` card, a separate `listen` card and a
separate `recall` card (43–45 cards per session). The completed conversion
folds presentation and listening into narration attached to one recall card
(15–21 cards per session). The card count therefore measures presentation
steps, not teaching coverage:

- old FSI 28: 260 cards, 79 recall/build cards, 79 distinct targets;
- new FSI 28: 121 cards, **108** recall/build cards, **80** distinct targets.

The new chapter has more recall/build practice cards (and one more distinct
target) than the draft while using fewer total cards.

## 2. Characters no longer present

The validator's `characters` figure is a count of distinct characters used by
current cards: 458 → 453. That is a **net** change of five, not five removals.
Eight characters left and three entered:

| Removed from card use | Where they occurred in the old draft |
|---|---|
| 傳, 像, 訊 | FSI 28 Session 5 explanation prose: `傳訊息`, `視像通話` |
| 價, 隻 | FSI 28 Session 2 integrated-task example: `只要價錢差唔多…買呢隻` |
| 煩, 貨 | FSI 28 Session 6 vocabulary prose: `貨 goods`, `麻煩` |
| 附 | dropped old sentence `我要去附近郵局寄信。` |

| Added to card use | Source |
|---|---|
| 左, 直, 轉 | new listening answer `一直行，轉左就係。` |

These were incidental characters in explanatory prose or in one dropped
sentence, not characters removed from the learner corpus. The character
resource set is unchanged: **681 character JSON files in both releases, 0
removed**, and the subset font has the **same SHA-256**
(`06abe6d5…`) in both releases. No glyph or character data was lost.

## 3. Why lessons rose by only one although FSI 28 has seven sessions

The FSI 27 release already contained six FSI 28 lessons — the earlier draft
(`fsi-original-28-day-01` … `day-06`) — because the next chapter's draft ships
with the previous release. Completing the chapter added only
`fsi-original-28-day-07`:

- FSI 27 release: 6 FSI 28 lessons;
- FSI 28 release: 7 FSI 28 lessons;
- total lessons: 55 → 56.

The same step happened when FSI 27 was completed (54 → 55, adding
`fsi-original-27-day-07`). Lesson ids `01`–`06` are preserved; `07` is new.

## 4. Were any completed chapters, cards, vocabulary or audio removed?

No release resource was removed. Full recursive diff of the two release
directories (`diff -rq`):

| Result | Count | Detail |
|---|---:|---|
| Removed files | **0** | — |
| Added files | 132 | 124 audio files, 7 FSI 28 narration sidecars, 1 bundle (`day-07`) |
| Changed files | 15 | 6 FSI 28 bundles, `audio/manifest.json`, `lexicon.json`, `student/curriculum.json`, `version.js`, `index.html`, `preview.html`, `style.css`, `sw.js`, `student/index.html` |

`index.html`, `preview.html`, `style.css`, `sw.js`, `student/index.html` and
`version.js` differ only in the build string. No lesson bundle outside FSI 28
was touched.

Resource checks:

| Resource | FSI 27 | FSI 28 | Removed | Added |
|---|---:|---:|---:|---:|
| Audio manifest entries | 2,448 | 2,572 | 0 | 124 |
| Audio files | 2,413 | 2,537 | 0 | 124 |
| Lexicon word ids | 1,128 | 1,208 | 0 | 80 |
| Character JSON files | 681 | 681 | 0 | 0 |
| Narration sidecars (FSI 28) | 0 | 7 | 0 | 7 |
| Lessons | 55 | 56 | 0 | 1 |

Per-chapter distinct target sets:

| Chapter | Old | New | Shared | Removed | Added |
|---|---:|---:|---:|---:|---:|
| FSI 25 | 103 | 103 | 103 | 0 | 0 |
| FSI 26 | 121 | 121 | 121 | 0 | 0 |
| FSI 27 | 77 | 77 | 77 | 0 | 0 |
| FSI 28 | 79 | 80 | 76 | **3** | 4 |

### The one real content change: three old FSI 28 sentences are no longer taught

These three verified corpus sentences were in the old draft but are not used by
the final seven-session plan:

| Sentence | Old audio (still present) |
|---|---|
| 我打算去電報局打電報俾媽媽。 | `audio/fsi28-025.wav` |
| 我要去附近郵局寄信。 | `audio/fsi28-026.wav` |
| 我仲未得閒回佢信。 | `audio/fsi28-027.wav` |

They were not removed from the audio manifest, lexicon or SRS store; they are
simply not reached by a current card. This is an authoring omission to decide
on, not a resource deletion. Re-adding them would need no new audio.

The four new targets are `一直行，轉左就係。`, `佢想開個戶口。`,
`我唔識字㗎，又唔知要咩手續。` and `身份證。`.

## 5. Learner progress and expression-keyed SRS compatibility

Verified against the deployed `student/learner.js` and `student/app.js`:

- **Course identity is unchanged**: `cantonese-foundations` in both releases.
- **Lesson ids are stable**: FSI 25/26/27/28 keep `day-01`…`day-06`; only
  `day-07` is new for FSI 27 and FSI 28.
- **SRS keys are course-scoped and expression-based**, not card- or
  slide-based:
  `cantonese-foundations:lex:<lexId>` or
  `cantonese-foundations:expr:<normalized target>`.
  `normalizeExpression` strips surrounding whitespace and trailing
  `。！？!?` only.
- Of the 79 old FSI 28 targets, **76 normalize to exactly the same key** in the
  new release. The three dropped sentences keep their old items; the four new
  sentences create new items.
- `migrateSrsIdentity` never deletes course-scoped keys. Lesson-scoped legacy
  keys are moved to `legacyReviewItems`, not discarded.
- `reconcileReviewEnrollment` runs on load and backfills missing items for every
  completed lesson from the current lexicon, so expressions that are new inside
  a re-authored lesson still enter review.
- `lessonProgress` is keyed by lesson id and carries `started`, `completed`,
  `best`, `lastSlide`. `completed` and `best` are untouched by the conversion.
- A stale `lastSlide` cannot point past the new deck: `restoreTo` clamps to
  `contentCount()`, and a completed lesson reopens on the goals screen.
  Adaptive per-build keys include the build string, so the previous build's
  in-lesson slide marker is ignored rather than reused.
- Learned items collected before this deploy are local (`glon-l3-profiles-v1`);
  no migration requires a server record and no learner data is deleted.

Caveat: `lastSlide` is a numeric position. For a re-authored lesson the same
number can land on a different card. Completion state, scores and SRS history
are preserved; only the resume position can move.

### Displayed Jyutping does not always match the corrected plan

The player composes the Jyutping line from `lexicon.json` tokens; the lesson
plan's per-sentence Jyutping is not what the learner sees when a sentence is
tokenised into words. Live checks on the deployed release:

| Card | Live display | Plan/corpus |
|---|---|---|
| FSI 28 S02 `咁你有冇圖章呀？` | `gam3 …` | `gam2 …` |
| FSI 27 S06 `係真㗎。咁係唔係…中文…` | `gam3 … zung1 man4` | `gam2 … zung1 man2` |
| FSI 28 S04 `除非你問，我先講。` | `… maan6 …` | `… man6 …` |

The same pattern explains `介紹信同身份證。` rendering `fan6` in FSI 26 while
the standalone `身份證。` card renders `fan2`. These are vocabulary-entry
questions for native review, not regressions introduced by the FSI 28 release.
They are consolidated in the review register (section 7).

## 6. Deployed content manifest comparison

| Metric | FSI 27 release | FSI 28 release | Delta |
|---|---:|---:|---:|
| Build | `20261210-fsi27-complete-01` | `20261210-fsi28-complete-01` | — |
| Lessons | 55 | 56 | +1 |
| Parser cards | 1,460 | 1,321 | −139 |
| Card-audio resources referenced | 548 | 549 | +1 |
| Characters used | 458 | 453 | −5 net |
| Lexicon words | 1,128 | 1,208 | +80 |
| Audio manifest entries | 2,448 | 2,572 | +124 |
| Audio files on disk | 2,413 | 2,537 | +124 |
| Character data files | 681 | 681 | 0 |
| FSI 28 lessons | 6 (draft, 260 cards) | 7 (121 cards) | +1 lesson, −139 cards |
| FSI 28 narration sidecars | 0 | 7 | +7 |
| Font subset SHA-256 | `06abe6d5…` | `06abe6d5…` | identical |

Validation remains clean in both releases: **0 errors**, 37 informational
character findings (19 missing decomposition, 18 missing source geometry) in
each.

## 7. Native-speaker review register

All outstanding review questions from FSI 25–28 are consolidated, with lesson,
slide, live Jyutping and a playable audio reference, in:

- `docs/design/GL-CANTONESE-NATIVE-REVIEW-REGISTER-01.md` (54 sentence rows plus
  5 word-entry rows).

It includes the gam2/gam3 distinction, 囉噃, 有啲 and reduplication,
好似…一樣/咁, 分別, 好 + VP + 啦, 身份證, -gan, 邋遢/辣撻/皺, 山頂,
冇所謂/是但, 只要…就, 一…就, 將 O V, 除咗…之外, 除非…先, 不如…啦,
圖章/鎖匙/櫃桶, 電報/長途電話, and the unapproved TTS.

## Open items (no action taken)

1. **Three omitted sentences.** Decide whether to restore the three old FSI 28
   sentences listed in section 4. Audio already exists.
2. **Jyutping display vs plan.** `咁` is a single `gam3` word entry; `問` is
   `maan6` and its audio resource is the recording for 慢; `中文` is `man4`;
   `身份證` splits to `fan6` in one FSI 26 sentence; `冇所謂` is `so5` in the
   word entry and `so2` in the sentence. A fix is a lexicon/content change and
   needs approval.
3. **Report wording.** The FSI 27/28 completion notes describe plan-level
   corrections as if they were learner-visible. Either the lexicon is corrected
   or the notes should say the corrections are pending in the word entries.
4. **TTS approval.** All FSI 27/28 clips remain `approved: false`.

No speculative correction and no deployment was made for this audit.

## Evidence

- `/tmp/fsi27-audit-final2.json`, `/tmp/fsi28-audit.json` — validator output.
- `/tmp/rel-diff.txt` — `diff -rq` of the two release trees.
- `tools/validate-content.py` — card, character and audio counts.
- Live check script: `/var/tmp/pw/jyut_check.js`.
- Active preview: `/var/tmp/glon-fsi-preview-current` →
  `20261210-fsi28-complete-01`.

Accounts staging on **9456** remains active on `20261208-srs6`; production, the
canonical runtime and frozen S1 were not touched.
