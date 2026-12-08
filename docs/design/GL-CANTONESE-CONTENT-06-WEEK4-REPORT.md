# GL-CANTONESE-CONTENT-06 — Week 4: Numbers, counting and quantities

Date: 2026-12-08
Scope: Chapter 4 content only — lesson bundles, curriculum, lexicon,
contextual readings, audio, character resources and the CantoFont subset. No
application code, interpreter, presentation or server change.

Build label: **`20261208-content08` (prepared, not published)**
Staging copy: **`/var/tmp/glon-fsi-week4-stage`**
Integrated accounts staging (`:9456`) and production were not changed.

---

## 1. Curriculum

Chapter 4 — **Numbers, counting and quantities** is the fourth unit under main
unit 1 “Cantonese Foundations”. Visible numbering restarts at Lesson 1;
lesson IDs are stable.

| Lesson | File | Title | Cards |
|---|---|---|---|
| `fsi-04-day-01` | `fsi-04-day-01.glon` | Numbers zero to five | 26 |
| `fsi-04-day-02` | `fsi-04-day-02.glon` | Numbers six to ten | 28 |
| `fsi-04-day-03` | `fsi-04-day-03.glon` | Counting to ninety-nine | 30 |
| `fsi-04-day-04` | `fsi-04-day-04.glon` | How many people? | 31 |
| `fsi-04-day-05` | `fsi-04-day-05.glon` | Telephone numbers | 28 |
| `fsi-04-day-06` | `fsi-04-day-06.glon` | Numbers in conversation | 29 |

The active curriculum now contains all 24 lessons in order: Chapter 1 lessons
1–6, Chapter 2 lessons 1–6, Chapter 3 lessons 1–6, then Chapter 4 lessons 1–6.
The existing 18 lessons and their IDs are unchanged.

## 2. Lexical data

Required contextual readings supplied by the lesson specification:

```text
零 ling4     一 jat1     二 ji6      三 saam1    四 sei3
五 ng5       六 luk6     七 cat1     八 baat3    九 gau2
十 sap6      兩 loeng5    個 go3      人 jan4     幾 gei2
幾多 gei2 do1            電話 din6 waa2
號碼 hou6 maa5           電話號碼 din6 waa2 hou6 maa5
```

All 19 readings agree with the lexicon. **No contextual reading
disagreements were found.**

New entries:

```text
w:零  w:電  w:號碼  w:電話號碼
w:十一  w:十二  w:十五  w:十九  w:二十一  w:三十  w:三十五
w:四十六  w:九十九
w:一個人  w:兩個人  w:三個人  w:四個人  w:五個人
w:零二一  w:三五八  w:六七九四
```

Existing entries updated contextually:

- `w:cm-193` 二, `w:cm-31` 六, `w:cm-34` 九, `w:cm-35` 十 and `w:cm-38`
  二十 had numeric-only glosses; glosses and character glosses were
  normalised to word forms.
- `w:cm-82` 幾 was glossed “Quite / Pretty”; the Week 4 context needs the
  interrogative sense “how many (in questions)”.
- `w:兩` was narrowed to “two (before a classifier)” without changing its
  reading.
- `w:電話` had the simplified form `電话`; it is corrected to `电话`, and its
  per-character glosses were emptied because the whole word carries the
  meaning.

Nineteen sentence/phrase alignments were added across the six lessons, including
lesson-local alignments for the repeated Week 3 phrases `唔該再講一次。`,
`唔該講慢啲。` and `我聽得明。`.

### Authoring correction for teacher review

The supplied Lesson 23 card:

```text
recall "Ask someone to speak more slowly." "該講慢啲。" ...
```

omits the opening `唔`. The prepared lesson uses the standard polite form:

```text
recall "Ask someone to speak more slowly." "唔該講慢啲。" ...
```

This matches Lesson 24 and the Week 3 phrase. No other card text was changed.

## 3. Audio

Twenty TTS clips were generated through the existing Azure pipeline:

```text
word-ling4              word-din6
word-hou6-maa5          word-din6-waa2-hou6-maa5
word-sap6-jat1          word-sap6-ji6
word-sap6-ng5           word-sap6-gau2
word-ji6-sap6-jat1      word-saam1-sap6
word-saam1-sap6-ng5     word-sei3-sap6-luk6
word-gau2-sap6-gau2
word-jat1-go3-jan4      word-loeng5-go3-jan4
word-saam1-go3-jan4     word-sei3-go3-jan4
word-ng5-go3-jan4

fsi-04-s01  幾多個人呀？
fsi-04-s02  你電話號碼幾多呀？
```

Existing digit, classifier and telephone clips are reused where the reading
matches (`word-jat1`, `word-cm-193`, `word-saam1`, `word-sei3`, `word-ng5`,
`word-cm-31`, `word-cat1`, `word-baat3`, `word-cm-34`, `word-cm-38`,
`word-gei2-do1`, `word-go3`, `word-jan4`, `word-loeng5`,
`word-din6-waa2`).

### Telephone-practice sequences

The three practice sequences are **not** synthesised as numbers. Each was
assembled from the individual recorded digit clips with 300 ms gaps:

| Target | Resource | File | Digits |
|---|---|---|---|
| 零二一 | `fsi-04-seq-021` | `fsi-04-seq-021.wav` | 零, 二, 一 |
| 三五八 | `fsi-04-seq-358` | `fsi-04-seq-358.wav` | 三, 五, 八 |
| 六七九四 | `fsi-04-seq-6794` | `fsi-04-seq-6794.wav` | 六, 七, 九, 四 |

The manifest resource ID is the exact target text; the audio is the
concatenation of separate digit recordings. The clips are 24 kHz mono 16-bit,
about 6.06 s and 8.18 s long. No numerical interpretation is used.

## 4. Character resources and font

The 24 active lesson bundles use **73 unique CJK characters**. Two character
files were missing and were added from Make Me a Hanzi / hanzi-writer-data
2.0.1, with Unihan readings and radicals:

```text
零 U+96F6  ling4  radical 雨  13 strokes
碼 U+78BC  maa5   radical 石  15 strokes
```

`佢`, `喺` and `啲` remain the three metadata-only exceptions; `零` and `碼`
have full stroke geometry.

The CantoFont subset was rebuilt because the previous subset lacked 零 and 碼:

```text
chars       576
glyphs      582
bytes       337,672
sha256      30846cf659545da170ff158bdddc7f84a0467cf221b6e479293b6b4b329b1004
```

The new character list also covers the simplified forms 电, 码, 讲 and 识.
The unpublished stage’s `web/style.css` font cache token was **not** bumped;
publication must update the `?v=` token so browsers do not reuse the old font.

## 5. Validation

Command:

```sh
cd /var/tmp/glon-fsi-week4-stage
python3 tools/validate-content.py --content web \
  --source-index tools/makemeahanzi-graphics.txt \
  --base-url http://127.0.0.1:9947
```

Result:

```text
lessons: 24  cards: 620  audio: 142  characters: 73
findings: 6  errors: 0
      6  missing_source_data
```

The six informational findings remain the expected source-data gaps:

```text
3 character_decomposition_missing
3 character_source_geometry_absent   (佢, 喺, 啲)
```

The HTTP run used a temporary loopback static server rooted at the prepared
`web/` directory. Every character, audio, bundle, lexicon and manifest URL
resolved with **0 errors**; the server was stopped afterwards. No staging or
production listener was used.

Week 4 card audit:

```text
cards                            172
target-bearing cards             154
target-bearing with Jyutping     154
recall cards                      62
recall cards with complete audio   62
```

The validator prints the copied application shell’s build token
(`20261208-srs5`). The content pass itself is labelled `20261208-content08`;
it has not been deployed, so no application cache version was bumped.

## 6. Preserved in Git

- `lessons/fsi-04-day-01.glon` … `fsi-04-day-06.glon`
- `curriculum/clean-curriculum.json` and `data/curriculum-additions.json`
  (Chapter 4 unit and lessons; 24-lesson curriculum)
- `data/lexicon-additions.json` (21 new words and six lesson alignments)
- `data/week4-corrections.json` (this pass’s machine-readable record)
- `characters/data/96F6.json`, `characters/data/78BC.json`
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

## 7. Not changed

- No application code, interpreter, presentation, service worker or server
  configuration.
- The integrated accounts staging application at `:9456`, its database and
  the concurrent review were not touched.
- Nothing was published to production.
