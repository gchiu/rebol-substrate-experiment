# GL-LANG-CANTONESE — FSI 5-24, vocabulary-first

Date: 2026-12-25
Branch: `development/glon-languages-cantonese-fsi-vocab-01` (from `bb15edcf`)
Source tree: `integrations/glon-languages-card-lessons/fsi-vocab/`
Status: **provisional content; tested in an isolated preview; not deployed**

## 1. Position

Before this work the Cantonese course covered the foundation units (FSI 1-4,
adapted, `fsi-0N-day-MM`), FSI 16 Session 1 and FSI 25-30. FSI 5-15, the rest of
FSI 16 and FSI 17-24 were outstanding.

This branch converts all of them, which completes the course from FSI 1 to FSI 30:

- FSI 5-15 and FSI 17-24: one unit each (`unit-fsi-original-NN`), seven sessions
  per chapter (`fsi-original-NN-day-01` … `-day-07`), inserted in main unit 1 after
  `unit-numbers-counting` and before FSI 16;
- FSI 16: Sessions 2-7 (`fsi-original-16-day-02` … `-day-07`) appended to the
  existing `unit-fsi-original-16`. Session 1 is unchanged.

No existing lesson, lesson id, lexicon entry, recording or student record is changed.
The player, the runtime and S1 are unchanged.

## 2. Method

Each chapter follows the FSI text section by section: Basic Conversation in three
sessions, then the Notes and Drills, and Say It in Cantonese as the last session.
Each session follows the established vocabulary-first order:

1. new words: introduce card (listen and repeat), then recall (say it from the
   meaning);
2. the conversation lines built from those words (build cards: tiles to sentence);
3. a short grammar explanation;
4. listening comprehension (only where a recording exists);
5. role-play turns, said aloud and checked (recall);
6. a character card for one word of the session.

Earlier vocabulary comes back in later sentences and in substitution drills. The
Say It sessions ask learners to make their own sentences from what they have learned.

Every lesson is marked `contentStatus: provisional` until the tutor has reviewed it.

## 3. Rules the generator enforces

`tools/fsivocab.py` refuses to write a lesson that breaks any of these:

- a word is introduced before any card uses it. Foundation words count as known,
  and so does everything taught in earlier chapters. FSI 16 Session 1 counts only
  from chapter 16 on, because it sits after FSI 15 in the course;
- a word already taught is not introduced again as new. It is reviewed, or
  introduced with `new_meaning=True` when the chapter teaches a further meaning
  (12 cases, for example 得 'able to' in FSI 20 and 'how it is done' in FSI 22);
- word tables are cumulative, so a word keeps its taught reading and gloss;
- a recall prompt never contains its answer's characters;
- English narration has no Chinese characters. Cantonese narration plays only on
  introduce and listening cards, and only the card's own clip;
- each lesson stays under the reader's block limit (largest: 463 of 511 cells).

## 4. Audio

- **Cantonese.** No Cantonese speech is generated for these lessons. A card uses an
  existing course clip only if the clip's text is exactly the card's, or if it is the
  shared lexicon entry's own clip for that word and reading. Characters with more
  than one reading never borrow a clip by text, and narration clips are never used
  as card audio.

  Most of the existing course audio is Azure neural TTS made for the earlier
  lessons; only 8 clips in the course are teacher recordings. So the **618 cards
  with audio play the course's existing clips: 612 TTS and 6 teacher recordings.**
  Their audio has the same standing as the rest of the course; it is not
  teacher-approved.

  The other **2,403 cards** wait for the tutor. They share **1,733 recordings**
  (389 words, 1,344 sentences), listed once each, words first in lesson order, in
  `recording-queue/RECORDING-QUEUE.md`. The 127 listening cards without a
  recording are left out until one exists.
- **English narration.** 2,692 segments, made offline with Kokoro `af_heart` at
  speed 0.95. Every clip is checked with Whisper (§6). The narration on/off control
  is unchanged and independent of the Cantonese audio.

## 5. Lessons

| FSI | Topic | Sessions | Cards | Cards with course audio | of which teacher-recorded | Cards waiting for a recording |
|---:|---|---:|---:|---:|---:|---:|
| 5 | Visiting a friend | 7 | 250 | 78 | 0 | 126 |
| 6 | Shopping for clothes | 7 | 216 | 39 | 0 | 134 |
| 7 | At the grocery | 7 | 195 | 29 | 0 | 127 |
| 8 | Sizes, colours and prices | 7 | 209 | 58 | 0 | 111 |
| 9 | On the telephone | 7 | 205 | 60 | 0 | 107 |
| 10 | Asking the way | 7 | 182 | 22 | 0 | 126 |
| 11 | Paying and changing money | 7 | 182 | 35 | 2 | 108 |
| 12 | Where are you going? | 7 | 186 | 34 | 0 | 114 |
| 13 | Directing a taxi | 7 | 195 | 36 | 0 | 124 |
| 14 | Lunch in a Chinese restaurant | 7 | 206 | 35 | 0 | 132 |
| 15 | Which way, which floor? | 7 | 163 | 14 | 0 | 113 |
| 16 | What did you do yesterday? (Sessions 2-7) | 6 | 143 | 15 | 0 | 102 |
| 17 | Dates, trips, addresses | 7 | 185 | 20 | 0 | 130 |
| 18 | Before, after and how long | 7 | 168 | 15 | 0 | 121 |
| 19 | Settling in | 7 | 174 | 24 | 0 | 119 |
| 20 | By ship or by plane | 7 | 172 | 29 | 2 | 112 |
| 21 | Weather and comparisons | 7 | 171 | 23 | 0 | 116 |
| 22 | How well you do it | 7 | 163 | 10 | 2 | 121 |
| 23 | Hotel laundry; times of day | 7 | 182 | 22 | 0 | 128 |
| 24 | Tea on the veranda | 7 | 183 | 20 | 0 | 132 |
| **All** | | **139** | **3,730** | **618** | **6** | **2,403** |

Cards without an audio field (explanations and character cards) make up the rest.
The 116 characters that the base course lacks now have stroke and reading files,
made from Make Me a Hanzi and Unihan.

Course order after the build: foundation units 1-4, then FSI 5-15, FSI 16 (Session 1
as before, then Sessions 2-7), then FSI 17-24, all in main unit 1. FSI 25-30 stay
in main unit 2.

## 6. Tests

Test tree: a copy of the vocabulary-01 preview with the overlay, build
`20261225-fsi05-24-vocab-04`, served only on the VPS loopback interface. The browser run was Playwright Chromium on the VPS, one chapter per process (FSI 5-24, 60 runs, 25 Dec 2026, 09:55-15:34 UTC, that is 25-26 Dec NZ time), with no retries needed. Production
and the shared previews were not changed.

| Check | Result |
|---|---|
| Generator `--check` (committed output current) | pass |
| `test_fsi_lessons.py --static-only`: all 139 lessons in course order | **pass**: 3,730 cards; every card without audio is in the queue |
| Browser, desktop, every card | **pass**: 139 lessons, 3,730 cards opened, no page or console errors; recall and listen answers hidden until reveal; own recording played on all 604 introduce, recall and listen cards that have one (the other 14 cards with audio are build cards, checked statically) |
| Browser, phone width, every card | **pass**: the same 3,730 cards at phone width, no sideways scroll, 604/604 recordings played |
| Browser, narration order and the English-narration switch | **pass**, by sample: in each of the 20 chapters, one introduce card and one recall card with a recording (40), plus 2 listen cards, played with narration on. Introduce and listen cards played English, then the card's own recording, then English; on recall cards the answer's recording came only after reveal; no two clips overlapped. In all 20 chapters, switching English narration off stayed off in another lesson, and that lesson's Play still played its Cantonese recording. The narration texts of all 3,730 cards are checked by the generator, which fails a build if narration contains or plays a recall, build or listen answer. |
| Whisper check of every English narration clip | 2,692 clips: 2,459 exact, mean 0.989; the 13 below 0.8 are transcription spellings (digits, "Mr.", "alright", "passerby") |
| `validate-content.py` (course publication gate) | fails, as expected for provisional lessons: 1,539 errors are cards without a recording (the tutor queue); 13 are the shared-lexicon homophone clips (below); 2 are in FSI 25 and already in the base. No other errors. |
| `validate_jyutping.py --all-lessons` | Compared with the base: 2,403 new errors are cards without a recording; 66 are the homophone clips, by card and narration; 42 are five shared-lexicon words whose per-character readings disagree with the word reading (below); 6 are clips whose text differs from the card only by the full stop (唔該 / 唔該。). No errors in the new lexicon entries. |

Defects the tests found and that are fixed in this branch:

- **Course order.** The build put FSI 17-24 before the existing FSI 16 unit. FSI
  units are now ordered by chapter, and unit numbers in main unit 1 are positions
  (FSI 16 shows as Unit 16, not 5). Unit numbers are for display only; progress
  is keyed by lesson id, and the order of existing lessons is unchanged.
- **Narration clips used as card audio.** Four cards played Azure narration MP3s
  from FSI 26/29. Narration clips are now never used as card audio; those cards
  wait for a recording.
- **Test coverage.** The test ignored the FSI 16 Sessions 2-7 (added by extension)
  and did not apply the FSI 16 known-words rule; both are fixed.
- **Narration wording**, from the Whisper check: "Here is a new meaning." (was heard
  as "New meeting"); the FSI 24 servant is named by her role in prompts, because
  Kokoro does not say Ah Sei clearly; a clearer FSI 21 comparison explanation; the
  FSI 11 surprise particle 咦 described rather than spelled out.

## 7. For the tutor

`recording-queue/RECORDING-QUEUE.md` has two parts:

- **What to record**, in lesson order, words first;
- **Questions for the tutor**: 125 readings, characters and usages that this
  conversion chose without a native speaker. The FSI text is in Yale romanisation
  only, so every character is the conversion's. Examples:
  - 問 man6, where the shared lexicon has maan6, likely an error there;
  - 轉左 / 轉右 zyun2, where FSI has zyun3;
  - FSI 阿哥, written here as 哥哥;
  - 定係 for FSI 抑或;
  - FSI 唱散, 褪後 and 部;
  - 仔女 neoi5 or neoi2;
  - 火機 for FSI 打火機;
  - 左右 for FSI -度 'approximately';
  - 熨 for FSI tong;
  - 差 for FSI 曳 'awful';
  - 傾偈 gai2, where the shared lexicon has gai1.

Also for the tutor or lexicon maintainer, from the shared lexicon (not changed here):

- **Homophone clips.** Five shared lexicon entries play a clip recorded under another
  character with the same syllable:
  - 酒 uses the 走 clip (zau2);
  - 筆 uses the 不 clip (bat1);
  - 布 uses the 報 clip (bou3);
  - 架 uses the 㗎 clip (gaa3);
  - 衫 uses the 三 clip (saam1).

  The sound is the same, but the validators reject the text mismatch. A recording
  of each word would clear them.
- **Per-character readings.** Five entries' character readings disagree with the
  word reading:
  - 媽媽: maa4 maa1, characters maa1 maa1;
  - 爸爸: baa4 baa1, characters baa4 baa4;
  - 朝早: ziu1 zou2, but 朝 is listed as ciu4;
  - 大聲: daai6 seng1, but 聲 is listed as sing1;
  - 哎呀: aai1 jaa3, but 呀 is listed as aa3.

Nothing in the lessons is marked approved; the tutor's corrections go into the plan
files, and regeneration updates every card that uses the word.

## 8. Not converted

- Conversations for Listening (section IV of each chapter) need the FSI tapes;
  their unfamiliar-terms lists are used only where the drills need them.
- Some drills are covered in part. They are summarised in the grammar sessions,
  and the full drills are not repeated. Many are long mechanical substitution sets.
- Drills that need a recording (listening, choice of tone) wait for the tutor's
  recordings.

## 9. Licensing

The FSI *Cantonese Basic Course* (1970) is a US Government work in the public domain.
Character stroke data is from Make Me a Hanzi (Arphic Public License) and readings
from Unicode Unihan (Unicode licence), as for the FSI 29/30 characters. The English
narration is Kokoro (Apache 2.0) output.
