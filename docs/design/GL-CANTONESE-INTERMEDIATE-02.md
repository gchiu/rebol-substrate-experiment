# GL-CANTONESE-INTERMEDIATE-02 — FSI 25 Sessions 2–6

Date: 2026-12-08
Base content commit: **`5a43da6`**
Base tag: **`gl-cantonese-intermediate-01`**
This update tag: **`gl-cantonese-intermediate-02`**
Build: **`20261208-fsi25-06`**

Preview only: **https://160.30.240.168:9466/student/** (`canto` / `test`).
No production deployment and no changes to the accounts staging on `9456`.

---

## 1. Chapter

**FSI 25 — Complex conversational patterns** now has six sessions under
`unit-fsi-original-25`, main unit 2 “Upper-Intermediate Cantonese”. The FSI
source lesson number remains separate from the daily session numbering.

| Session | File | Title | Cards |
|---|---|---|---:|
| 1 | `fsi-original-25-day-01.glon` | Although... still... | 40 |
| 2 | `fsi-original-25-day-02.glon` | Correcting misunderstandings | 38 |
| 3 | `fsi-original-25-day-03.glon` | Mistaken assumptions | 38 |
| 4 | `fsi-original-25-day-04.glon` | Otherwise and giving advice | 38 |
| 5 | `fsi-original-25-day-05.glon` | Whenever, wherever and whatever | 39 |
| 6 | `fsi-original-25-day-06.glon` | Integrated conversation | 40 |

Session 1 is byte-for-byte unchanged. The beginner curriculum and its 25
lessons are preserved. The active curriculum now has 31 lessons and 894 cards.

These are modern FSI-inspired adaptations, not verbatim textbook
transcriptions.

## 2. Teaching design

Sessions 2–6 concentrate on spoken comprehension, oral recall, grammatical
substitution and increasingly complex sentences. Reading Chinese is optional.
They use only `explain`, `introduce`, `listen` and `recall`; there are no
character-recognition or written sentence-build cards.

- **Session 2** teaches `唔係…係…` and `唔係…而係…`, separating fact
  correction from reason explanation.
- **Session 3** contrasts `以為` with `覺得` and uses `原來` for a newly
  discovered fact, with an incorrect-assumption oral task.
- **Session 4** teaches `如果唔係` / standalone `唔係` as otherwise, and
  contrasts ordinary conditionals with warnings about consequences.
- **Session 5** teaches question words with `都` for permission and `無論`
  for universal statements.
- **Session 6** introduces an original eight-turn arrangement dialogue, then
  reconstructs it through listening and recall, followed by mixed revision
  from Sessions 1–5 and open-ended oral tasks.

## 3. Lexicon and audio

- 93 new lexicon entries, all with audio and contextual Jyutping.
- 34 explicit phrase alignments in each of Sessions 2–6 (170 total).
- 92 new vocabulary audio clips plus one reused existing clip (`w:留`), and 48 new sentence clips.
- Session 1’s 13 sentence clips are preserved.
- Every `introduce`, `listen` and `recall` target in Sessions 2–6 resolves to
  audio; every recall card has complete answer audio.

Readings include `而係 ji4 hai6`, `唔敢 m4 gam2`, `以為 ji5 wai4`,
`原來 jyun4 loi4`, `舖頭 pou3 tau2`, `閂門 saan1 mun4`, `瞓唔着 fan3 m4 zoek6`,
`幾時 gei2 si4`, `無論 mou4 leon6`, `下個禮拜 haa6 go3 lai5 baai3` and
`到時見 dou3 si4 gin3`.

## 4. Characters and font

The 31 active lessons use **207 unique CJK characters**. Forty-one character
files were added; the active set is fully versioned. Ten characters remain
metadata-only because Make Me a Hanzi / hanzi-writer-data 2.0.1 has no stroke
geometry: `㗎 佢 冇 咁 咗 哋 啲 喺 嚟 攰`. No decomposition or stroke geometry was
invented.

CantoFont was rebuilt for the expanded character set:

```text
chars       702
glyphs      708
bytes       428,036
sha256      5ea5cf94dd93a62f79c513a3d56833a06e018cad5fd2ffd8c2a10fc9ad7f3503
```

## 5. Validation

```text
lessons: 31  cards: 894  audio: 246  characters: 207
findings: 20  errors: 0
     20  missing_source_data
```

The 20 findings are informational: 10 missing decompositions and the 10
expected no-geometry characters. The HTTP gate ran against a temporary
loopback static server and resolved every lesson, audio, character, font,
JavaScript and manifest URL with 0 errors.

Per-session audit:

```text
Session 1  40 cards  34 target-bearing  34 Jyutping   7 recall   7 with audio
Session 2  38 cards  34 target-bearing  34 Jyutping  11 recall  11 with audio
Session 3  38 cards  34 target-bearing  34 Jyutping  10 recall  10 with audio
Session 4  38 cards  34 target-bearing  34 Jyutping  10 recall  10 with audio
Session 5  39 cards  34 target-bearing  34 Jyutping  10 recall  10 with audio
Session 6  40 cards  34 target-bearing  34 Jyutping  12 recall  12 with audio
```

## 6. Preview

The existing isolated preview service was updated in place on port 9466:

```text
URL          https://160.30.240.168:9466/student/
Auth         canto / test
Service      glon-fsi-preview.service
Root         /var/tmp/glon-fsi-fsi25-06-preview-web
Build        20261208-fsi25-06
Default      main-2 → unit-fsi-original-25
```

The preview opens directly on the FSI 25 chapter. Session 6 was opened in a
headless browser through its goals screen and first slide (40 cards) with 0
page errors. All six sessions are available in the chapter.

The preview cache/build version was bumped from `20261208-srs5` to
`20261208-fsi25-06` so existing service-worker caches reload the new lexicon,
manifest, lessons and font. The preview remains on its self-signed certificate.

## 7. Git contents

- five new lesson files in `lessons/fsi-original-25/`
- updated `curriculum/clean-curriculum.json` and
  `data/curriculum-additions.json` (31-lesson curriculum)
- `data/lexicon-additions.json` (93 entries and six lesson alignment sets)
- `data/fsi25-06-corrections.json`
- 41 new `characters/data/` files (207 active characters total)
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

Session 1’s lesson file is unchanged.

## 8. Not changed

- No production Caddy configuration or production site.
- No changes to the accounts staging on `9456` or its database.
- No application code or new teaching functionality.
- The Glon runtime was not modified.
