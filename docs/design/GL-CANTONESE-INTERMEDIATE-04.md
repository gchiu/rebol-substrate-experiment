# GL-CANTONESE-INTERMEDIATE-04 — FSI Lesson 27

Date: 2026-12-08
Base content commit: **`bc68c32`**
Build: **`20261208-fsi27-source`**
Tag: **`gl-cantonese-intermediate-04`**

Preview only: **https://160.30.240.168:9466/student/** (`canto` / `test`).
No production deployment, runtime change, application-code change or accounts
staging change on `9456`.

---

## 1. Source

The chapter follows the original **FSI Cantonese Basic Course, Volume 2
(1970), Lesson 27, printed pages 262–282**. The source conversation compares
foreigners studying Cantonese and Mandarin, then drills similarity, quantity,
every/all/most, actuality, protest and difference.

The source was obtained from the public Internet Archive copy of the FSI
student text. The FSI romanization was transcribed into modern traditional
Chinese with contextual Jyutping; it was not copied as romanization.

### Source-page mapping

| Session | Title | Cards | Source pages / sections |
|---|---|---:|---|
| 1 | Foreigners studying Chinese | 45 | 262–264 Buildup and Recapitulation |
| 2 | Similar and some | 40 | 265–266 Notes 1–2; 269–270 Drills 1–2 |
| 3 | Every, all and most | 40 | 266–267 Notes 3–4; 275 Drill 10 |
| 4 | Actually, protest and difference | 40 | 268–269 Notes 5–7; 272–274 Drills 6–8 |
| 5 | Comparison and structural drills | 40 | 269–277 Drills 3–5, 9, 11–12 |
| 6 | Listening and saying it | 40 | 279–282 Say it in Cantonese; vocabulary checklist |

## 2. Chapter and curriculum

**FSI 27 — Comparing languages** is Chapter 3 under Upper-Intermediate
Cantonese, after FSI 25 and FSI 26. FSI source numbering remains distinct from
daily session numbering.

```text
FSI 25 — Complex conversational patterns   6 sessions, 232 cards (preserved)
FSI 26 — Hiring a cook                    6 sessions, 253 cards (preserved)
FSI 27 — Comparing languages              6 sessions, 245 cards
Beginner curriculum                       25 lessons (preserved)
Active curriculum                         43 lessons, 1,391 cards
```

Each session has 40–45 cards. The chapter prioritises spoken Cantonese,
listening comprehension, oral recall and productive sentence construction.
Literacy remains optional.

## 3. Source-based material versus newly authored practice

The lesson `explain` cards distinguish the two.

**Source-based material:**

- Consulate conversation about foreigners studying Cantonese and Mandarin.
- `似` / `好似` / `唔似`; `有啲` some and paired `有啲…有啲…`.
- Duplicated measures with `都` for every/all; `多數` most.
- `其實` actually; `囉噃` good-natured protest; `唔同` / `一樣`.
- `好似…一樣` and `好似…咁` comparison drills.
- Say it in Cantonese prompts and source-style replies.

**Newly authored supplementary practice:**

- Additional substitution and expansion combinations.
- Selected modern examples and Session 6 role-play.
- Open-ended oral tasks.

The printed FSI dialogue was not reproduced verbatim. The adaptation preserves
the source teaching situation, vocabulary, structures and drill sequence.
Modern traditional characters and contextual Jyutping replace the original FSI
romanization.

## 4. Lexicon and audio

- 81 new lexicon entries, all with contextual Jyutping and audio.
- 81 new word clips.
- 70 new sentence clips.
- 151 new clips this chapter; 374 audio resources used across the active
  curriculum.
- Every `introduce`/`listen`/`recall` target in FSI 27 has audio; every recall
  card has complete answer audio.

Session alignment counts:

```text
Session 1  41   Session 2  36   Session 3  36
Session 4  35   Session 5  36   Session 6  36
```

## 5. Characters and font

The 43 active lessons use **330 unique CJK characters**. Thirty-four character
files were added. Fifteen characters remain metadata-only because Make Me a
Hanzi / hanzi-writer-data 2.0.1 has no stroke geometry:

```text
㗎 佢 冇 咁 咗 哋 啱 啲 喺 嗰 嗱 噃 嚟 諗 攰
```

No decomposition or stroke geometry was invented.

CantoFont was rebuilt:

```text
chars       826
glyphs      832
bytes       518,572
sha256      df9124b23270a4d18c671630b5db9daf6f94f32e2d82b9e691d4a11c27d3c34f
```

## 6. Validation

```text
lessons: 43  cards: 1,391  audio: 374  characters: 330
findings: 30  errors: 0
     30  missing_source_data
```

The 30 findings are informational: 15 missing decompositions and the 15
expected no-geometry characters. The HTTP gate ran against a temporary
loopback static server and resolved every lesson, audio, character, font,
JavaScript and manifest URL with 0 errors.

Per-session audit:

```text
Session 1  45 cards  41 target-bearing  41 Jyutping  14 recall  14 with audio
Session 2  40 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
Session 3  40 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
Session 4  40 cards  35 target-bearing  35 Jyutping  12 recall  12 with audio
Session 5  40 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
Session 6  40 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
```

## 7. Preview

The existing isolated preview on port 9466 was updated in place:

```text
URL          https://160.30.240.168:9466/student/
Auth         canto / test
Service      glon-fsi-preview.service
Root         /var/tmp/glon-fsi-fsi27-preview-web
Build        20261208-fsi27-source
Default      main-2 → unit-fsi-original-27
```

All six FSI 27 sessions were opened through their goals screens and first
slides in a headless browser with 0 page errors. FSI 25 and FSI 26 remain
available in the same preview.

## 8. Git contents

- six new lesson files in `lessons/fsi-original-27/`
- `lessons/fsi-original-27/README.md`
- updated curriculum files (43 lessons)
- `data/lexicon-additions.json` — 81 new entries and six alignment sets
- `data/fsi27-corrections.json`
- active `characters/data/` set (330 characters)
- updated font character list and checksum
- Report: this document

## 9. Not changed

- No runtime, application code or new teaching functionality.
- No production deployment or production Caddy change.
- No changes to accounts staging on `9456` or its database.
- All 37 existing lessons and 1,146 cards are preserved.
