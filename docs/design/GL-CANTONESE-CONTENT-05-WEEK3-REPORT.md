# GL-CANTONESE-CONTENT-05 — Week 3: Speaking and understanding Cantonese

Date: 2026-12-08
Scope: Chapter 3 content only — lesson bundles, curriculum, lexicon,
contextual readings, audio and character resources. No application code,
interpreter, presentation or server change.

Build label: **`20261208-content07` (prepared, not published)**
Staging copy: **`/var/tmp/glon-fsi-week3-stage`**
Integrated accounts staging (`:9456`) and production were not changed.

---

## 1. Curriculum

Chapter 3 — **Speaking and understanding Cantonese** is the third unit under
main unit 1 “Cantonese Foundations”. Visible numbering restarts at Lesson 1;
lesson IDs are stable.

| Lesson | File | Title | Cards |
|---|---|---|---|
| `fsi-03-day-01` | `fsi-03-day-01.glon` | Do you speak Cantonese? | 27 |
| `fsi-03-day-02` | `fsi-03-day-02.glon` | I speak a little Cantonese | 23 |
| `fsi-03-day-03` | `fsi-03-day-03.glon` | I understand | 26 |
| `fsi-03-day-04` | `fsi-03-day-04.glon` | Please say that again | 24 |
| `fsi-03-day-05` | `fsi-03-day-05.glon` | Please speak more slowly | 24 |
| `fsi-03-day-06` | `fsi-03-day-06.glon` | Managing a conversation | 28 |

The active curriculum now contains 18 lessons in order: Chapter 1 lessons
1–6, Chapter 2 lessons 1–6, then Chapter 3 lessons 1–6. Chapter 1 and 2
content and lesson IDs are unchanged.

## 2. Lexical data

Required contextual readings supplied by the lesson specification:

```text
識 sik1            講 gong2          廣東話 gwong2 dung1 waa2
少 siu2            少少 siu2 siu2    聽 teng1
明 ming4           得 dak1           聽得明 teng1 dak1 ming4
聽唔明 teng1 m4 ming4                唔該 m4 goi1
再 zoi3            一 jat1           次 ci3
一次 jat1 ci3      慢 maan6          啲 di1
慢啲 maan6 di1
```

All 18 readings agree with the lexicon. **No contextual reading
disagreements were found.**

Gloss and form notes for teacher review:

- `得` remains `dak1`; its gloss was narrowed to “can; possibility
  complement” for the `聽得明` construction.
- `唔該` remains `m4 goi1`; its gloss now records please / excuse me / thanks
  for a service.
- `廣東話` per-character glosses were emptied because the whole word carries
  the meaning, following the Chapter 2 place-name component policy.
- `少少` reuses the existing entry `w:cm-93` (`siu2 siu2`) rather than adding a
  duplicate surface.
- `識` and `講` now carry the correct simplified forms `识` and `讲` in the
  lexicon metadata; the course still enforces Traditional script.

New entries:

```text
w:少  w:明  w:識講  w:唔識  w:識唔識  w:聽得明  w:聽唔明
w:再  w:次  w:一次  w:再講一次  w:啲  w:慢啲  w:講慢啲
```

Existing entries updated contextually: `w:唔該`, `w:廣東話`, `w:得`, `w:聽`,
`w:講`, `w:識`.

Sentence alignment adds 82 phrase alignments across the six lessons. Each
sentence target is split into existing lexical words plus punctuation; the
player does not infer readings.

## 3. Audio

Twenty-four genuinely missing clips were generated through the existing Azure
pipeline (`tools/authoring/audio.py`):

```text
word-siu2              word-ming4              word-sik1-gong2
word-m4-sik1           word-sik1-m4-sik1       word-teng1-dak1-ming4
word-teng1-m4-ming4    word-zoi3               word-ci3
word-jat1-ci3          word-zoi3-gong2-jat1-ci3
word-di1               word-maan6-di1          word-gong2-maan6-di1

fsi-03-s01 你識唔識講廣東話呀？
fsi-03-s02 佢識講少少廣東話。
fsi-03-s03 佢識講廣東話。
fsi-03-s04 唔該再講一次。
fsi-03-s05 唔該講慢啲。
fsi-03-s06 我唔識講廣東話。
fsi-03-s07 我聽唔明。
fsi-03-s08 我聽得明。
fsi-03-s09 我識講少少廣東話。
fsi-03-s10 我識講廣東話。
```

Manifest resource IDs for the ten sentence clips are the exact sentence text,
matching the existing content convention; the files use the ASCII
`fsi-03-sNN.wav` names. Every empty audio field resolves; prior Chapter 1 and 2
sentence recordings are reused for the recall/listen recap cards. Audio
binaries remain in the staging `web/audio` directory and are not versioned in
Git, as in previous content passes.

## 4. Character resources

The 18 active lesson bundles use **56 unique CJK characters**. Thirteen
character files were absent from the versioned set and were added unchanged
from the existing Make Me a Hanzi / hanzi-writer-data 2.0.1 and Unihan data:

```text
一 啲 少 廣 得 慢 東 次 聽 話 該 講 識
```

`啲` (U+5572) is absent from Make Me a Hanzi / hanzi-writer-data 2.0.1. Its
file keeps `strokeData: false` with empty `strokes`/`medians`; Unihan
`kRSUnicode` supplies radical 口 and `kTotalStrokes` confirms 11 strokes. The
panel shows its explicit fallback instead of inventing geometry. The other two
metadata-only exceptions, 佢 and 喺, are unchanged.

The committed CantoFont character collection already covers all 56 active
characters, and the staged font checksum is unchanged
(`c4e0c89ee5251ff7ac8a7d6df14f2117d616dc3cbe39f9ff4d2ceb1ca1cc526c`).
No font rebuild was needed.

## 5. Validation

Command:

```sh
cd /var/tmp/glon-fsi-week3-stage
python3 tools/validate-content.py --content web \
  --source-index tools/makemeahanzi-graphics.txt
```

Result:

```text
lessons: 18  cards: 448  audio: 105  characters: 56
findings: 6  errors: 0
      6  missing_source_data
```

The six informational findings are the expected source-data gaps:

```text
3 character_decomposition_missing
3 character_source_geometry_absent   (佢, 喺, 啲)
```

Audit of the 152 Week 3 cards:

```text
target-bearing cards                 132
target-bearing with Jyutping         132
recall cards                          49
recall cards with complete audio      49
```

No lesson, target, audio or character reference is unresolved. The same gate
was also run with `--base-url http://127.0.0.1:9946` against a temporary
loopback static server rooted at the prepared `web/` directory: every
character, audio, bundle, lexicon and manifest URL resolved, still with
**0 errors**. The temporary server was stopped afterwards; no staging or
production listener was used.

The validator prints the copied application shell’s build token
(`20261208-srs5`). The content pass itself is labelled `20261208-content07`;
it has not been deployed, so no cache version was bumped.

## 6. Preserved in Git

- `lessons/fsi-03-day-01.glon` … `fsi-03-day-06.glon`
- `curriculum/clean-curriculum.json` and `data/curriculum-additions.json`
  (Chapter 3 unit and lessons)
- `data/lexicon-additions.json` (14 new words and six lesson alignments)
- `data/week3-corrections.json` (this pass’s machine-readable record)
- `characters/data/` (13 new files; now 56 active characters)
- `characters/README.md` (18 active lessons; 啲 exception)

## 7. Not changed

- No application code, interpreter, presentation, service worker or server
  configuration.
- The integrated accounts staging application at `:9456`, its database and
  Claude’s persistence tests were not touched.
- Nothing was published to production.
