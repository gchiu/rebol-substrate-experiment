# GL-CANTONESE-INTERMEDIATE-03 — FSI Lesson 26

Date: 2026-12-08
Base content commit: **`5d54fc7`**
Build: **`20261208-fsi26-source`**
Tag: **`gl-cantonese-intermediate-03`**

Preview only: **https://160.30.240.168:9466/student/** (`canto` / `test`).
No production deployment, runtime change, application-code change or accounts
staging change on `9456`.

---

## 1. Source

The chapter follows the original **FSI Cantonese Basic Course, Volume 2
(1970), Lesson 26, printed pages 239–261**. The source conversation concerns a
woman applying for employment as a cook in the Wong household.

The source was obtained from the public Internet Archive copy of the FSI
Cantonese Basic Course student text and checked against the printed lesson
sequence. The FSI romanization was transcribed into modern traditional Chinese
with contextual Jyutping; it was not copied as romanization.

### Source-page mapping

| Session | Title | Cards | Source pages / sections |
|---|---|---:|---|
| 1 | The telephone and the interview | 45 | 239–243: Buildup and Recapitulation |
| 2 | Actions in progress and completed | 45 | 244–246 Notes 1–2; 254–256 Drills 9–11 |
| 3 | Such work, such pay | 42 | 246–248 Notes 3–6; 249–253 Drills 1–3, 6 |
| 4 | Breakdowns and waiting | 41 | 250–256 Drills 4–5, 7–12 |
| 5 | Listening and saying it | 37 | 258–259 Conversations for Listening / Say it in Cantonese |
| 6 | The hiring conversation | 43 | 239–261 integrated; vocabulary checklist 259–261 |

## 2. Chapter and curriculum

**FSI 26 — Hiring a cook** is the second chapter under main unit 2
“Upper-Intermediate Cantonese”, after FSI 25. The FSI source lesson number
remains distinct from daily session numbering.

```text
FSI 25 — Complex conversational patterns   6 sessions, 232 cards (preserved)
FSI 26 — Hiring a cook                    6 sessions, 253 cards
Beginner curriculum                       25 lessons (preserved)
Active curriculum                         37 lessons, 1,146 cards
```

Each session has 37–45 cards. The chapter prioritises listening comprehension
and spontaneous spoken production, uses complete conversational exchanges, and
includes substitution, expansion, transformation and response drills.

## 3. Source-based material versus newly authored practice

The lesson `explain` cards distinguish the two.

**Source-based material:**

- Wong household cook interview, Buildup and Recapitulation.
- `打緊電話`, `坐吓先`, `講完電話`; `緊` action in progress; `完` completion;
  `未` / `仲未` not yet.
- `gam` such / this way; `ji ngoih` outside; VO-ge occupations; `冇所謂嘅`
  and `是但啦`.
- Source drills on responsibility (`如果爛咗，我一定負責`), broken objects
  (`壞咗添`), waiting (`等陣先`), completion questions, `-hah`, and
  `-gan` expansions.
- Say it in Cantonese prompts and source-style replies.

**Newly authored supplementary practice:**

- Additional substitution, expansion, transformation and response
  combinations.
- The Session 6 English-to-Cantonese role-play.
- Selected modern examples used to vary the source patterns.

The printed FSI dialogue was not reproduced verbatim. The adaptation preserves
the source teaching situation, vocabulary, structures and drill sequence.
Modern traditional characters and contextual Jyutping replace the original FSI
romanization.

## 4. Lexicon and audio

- 102 new lexicon entries, all with contextual Jyutping and audio.
- 99 new word clips plus 3 reused existing clips.
- 70 new sentence clips.
- 169 new clips this chapter; 304 audio resources used across the active
  curriculum.
- Every `introduce`/`listen`/`recall` target in FSI 26 has audio; every recall
  card has complete answer audio.

Session alignment counts:

```text
Session 1  40   Session 2  39   Session 3  36
Session 4  36   Session 5  33   Session 6  39
```

## 5. Characters and font

The 37 active lessons use **279 unique CJK characters**. Forty-nine character
files were added. Twelve characters remain metadata-only because Make Me a
Hanzi / hanzi-writer-data 2.0.1 has no stroke geometry:

```text
㗎 佢 冇 咁 咗 哋 啱 啲 喺 嗰 嗱 嚟 攰
```

No decomposition or stroke geometry was invented.

CantoFont was rebuilt:

```text
chars       784
glyphs      790
bytes       488,288
sha256      94a19447da3bf7ea64eafe96a42ee2ab56d3ffd796aa8ffe86c4e9a192a8cc85
```

## 6. Validation

```text
lessons: 37  cards: 1,146  audio: 304  characters: 279
findings: 26  errors: 0
     26  missing_source_data
```

The 26 findings are informational: 13 missing decompositions and the 13
expected no-geometry characters. The HTTP gate ran against a temporary
loopback static server and resolved every lesson, audio, character, font,
JavaScript and manifest URL with 0 errors.

Per-session audit:

```text
Session 1  45 cards  40 target-bearing  40 Jyutping  14 recall  14 with audio
Session 2  45 cards  39 target-bearing  39 Jyutping  14 recall  14 with audio
Session 3  42 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
Session 4  41 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
Session 5  37 cards  33 target-bearing  33 Jyutping  11 recall  11 with audio
Session 6  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
```

## 7. Preview

The existing isolated preview on port 9466 was updated in place:

```text
URL          https://160.30.240.168:9466/student/
Auth         canto / test
Service      glon-fsi-preview.service
Root         /var/tmp/glon-fsi-fsi26-preview-web
Build        20261208-fsi26-source
Default      main-2 → unit-fsi-original-26
```

All six FSI 26 sessions were opened through their goals screens and first
slides in a headless browser with 0 page errors. The FSI 25 chapter remains
available in the same preview.

## 8. Git contents

- six new lesson files in `lessons/fsi-original-26/`
- `lessons/fsi-original-26/README.md`
- updated `curriculum/clean-curriculum.json` and
  `data/curriculum-additions.json` (37 lessons)
- `data/lexicon-additions.json` — 102 new entries and six alignment sets
- `data/fsi26-corrections.json`
- active `characters/data/` set (279 characters)
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

## 9. Not changed

- No runtime, application code or new teaching functionality.
- No production deployment or production Caddy change.
- No changes to accounts staging on `9456` or its database.
- All 31 existing lessons and 893 cards from the previous content state are
  preserved; FSI 25 remains intact.
