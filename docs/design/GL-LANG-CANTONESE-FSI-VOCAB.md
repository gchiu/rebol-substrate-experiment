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

- **Cantonese.** No Cantonese speech is synthesised. A card reuses an approved
  recording only when that recording has exactly the card's text, or when the
  lexicon entry for that word and reading has one; characters with more than one
  reading never borrow a clip by text. 357 cards reuse an existing recording. All
  other expressions are in one deduplicated queue for the tutor
  (`recording-queue/RECORDING-QUEUE.md`): 1,727 items, 386 words and 1,341 sentences,
  words first, in lesson order. Listening cards without a recording (127) are left
  out until one exists.
- **English narration.** 2,692 segments, Kokoro `af_heart`, speed 0.95, made offline.
  Every clip is checked with Whisper (§6). The narration on/off control is
  unchanged and independent of the Cantonese audio.

## 5. Lessons

| FSI | Topic | Sessions | Cards | With a recording | Waiting for one | Listening held back |
|---:|---|---:|---:|---:|---:|---:|
| 5 | Visiting a friend | 7 | 250 | 43 | 107 | 5 |
| 6 | Shopping for clothes | 7 | 216 | 23 | 111 | 9 |
| 7 | At the grocery | 7 | 195 | 17 | 111 | 7 |
| 8 | Sizes, colours and prices | 7 | 209 | 33 | 94 | 7 |
| 9 | On the telephone | 7 | 205 | 33 | 92 | 7 |
| 10 | Asking the way | 7 | 182 | 12 | 100 | 6 |
| 11 | Paying and changing money | 7 | 182 | 21 | 88 | 7 |
| 12 | Where are you going? | 7 | 186 | 20 | 96 | 7 |
| 13 | Directing a taxi | 7 | 195 | 19 | 103 | 6 |
| 14 | Lunch in a Chinese restaurant | 7 | 206 | 22 | 108 | 7 |
| 15 | Which way, which floor? | 7 | 163 | 9 | 88 | 6 |
| 16 | What did you do yesterday? (Sessions 2-7) | 6 | 143 | 9 | 89 | 5 |
| 17 | Dates, trips, addresses | 7 | 185 | 14 | 109 | 6 |
| 18 | Before, after and how long | 7 | 168 | 9 | 98 | 6 |
| 19 | Settling in | 7 | 174 | 14 | 99 | 6 |
| 20 | By ship or by plane | 7 | 172 | 16 | 95 | 6 |
| 21 | Weather and comparisons | 7 | 171 | 12 | 102 | 6 |
| 22 | How well you do it | 7 | 163 | 7 | 100 | 6 |
| 23 | Hotel laundry; times of day | 7 | 182 | 12 | 104 | 6 |
| 24 | Tea on the veranda | 7 | 183 | 12 | 106 | 6 |
| **All** | | **139** | **3,730** | **357** | **2,000** | **127** |

116 characters that the base course lacks have new stroke and reading files, made
from Make Me a Hanzi and Unihan.

## 6. Tests

See §9 for the results of the final run.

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

Nothing in the lessons is marked approved; the tutor's corrections go into the plan
files, and regeneration updates every card that uses the word.

## 8. Not converted

- Conversations for Listening (section IV of each chapter) need the FSI tapes;
  their unfamiliar-terms lists are used only where the drills need them.
- Some drills are covered in part. They are summarised in the grammar sessions,
  and the full drills are not repeated. Many are long mechanical substitution sets.
- Drills that need a recording (listening, choice of tone) wait for the tutor's
  recordings.

## 9. Test record

(Filled in from the final run; see the end of this file.)

## 10. Licensing

The FSI *Cantonese Basic Course* (1970) is a US Government work in the public domain.
Character stroke data is from Make Me a Hanzi (Arphic Public License) and readings
from Unicode Unihan (Unicode licence), as for the FSI 29/30 characters. The English
narration is Kokoro (Apache 2.0) output.
