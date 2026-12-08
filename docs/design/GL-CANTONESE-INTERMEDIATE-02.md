# GL-CANTONESE-INTERMEDIATE-02 — FSI 25 source-based revision

Date: 2026-12-08
Base content commit: **`5a43da6`**
Base tag: **`gl-cantonese-intermediate-01`**
Revision tag: **`gl-cantonese-intermediate-02`**
Build: **`20261208-fsi25-source`**

Preview only: **https://160.30.240.168:9466/student/** (`canto` / `test`).
No production deployment and no changes to accounts staging on `9456`.

This revision supersedes the earlier proposed Sessions 2–6 outline. It follows
the verified teaching objectives of the original FSI Cantonese Basic Course,
Volume 2 (1970), Lesson 25, printed pages 219–238.

---

## 1. Chapter

**FSI 25 — Complex conversational patterns** has six sessions under
`unit-fsi-original-25`, main unit 2 “Upper-Intermediate Cantonese”. FSI source
numbering remains distinct from daily session numbering.

| Session | File | Title | Cards |
|---|---|---|---:|
| 1 | `fsi-original-25-day-01.glon` | Although... still... | 40 |
| 2 | `fsi-original-25-day-02.glon` | Mistaken assumptions | 36 |
| 3 | `fsi-original-25-day-03.glon` | Describing sensations and food | 40 |
| 4 | `fsi-original-25-day-04.glon` | Giving advice | 38 |
| 5 | `fsi-original-25-day-05.glon` | Indefinite question words | 38 |
| 6 | `fsi-original-25-day-06.glon` | Integrated oral practice | 40 |

Session 1 is byte-for-byte unchanged. The beginner curriculum and its 25
lessons are preserved. The active curriculum has 31 lessons and 893 cards.

## 2. Verified source objectives

- **Session 2:** `以為` for mistaken belief and uncertain impression; the
  mother-and-son bedtime conversation; `仲以為`; particles `添` and `呀`.
- **Session 3:** adjective reduplication with `哋` and contextual tone changes
  (`餓餓哋`, `凍凍哋`, `辣辣哋`, `重重哋`); hunger, sleepiness, refrigerator,
  spoiled fruit, discarding, crispness and sweetness; `又…又…`.
- **Session 4:** `好 + verb phrase + 啦` as friendly advice; contrast with
  `唔好`; `精神` as energy and feeling well; `如果唔係` and shortened `唔係`
  as otherwise; cautious explanation of `囉`; the coffee-and-sleep contrast.
- **Session 5:** the three indefinite question-word patterns from printed
  pages 226–227: question word + `都`; repeated question word with `就`;
  negative verb plus a non-interrogative question word.
- **Session 6:** consolidation of the mother-and-son conversation through
  expansion, substitution, transformation and response drills, with
  unfamiliar examples and open-ended oral tasks.

Modern traditional characters and contextual Jyutping replace the original
FSI romanization. Listening and speaking are prioritised; Chinese literacy
remains optional. Sessions 2–6 use only `explain`, `introduce`, `listen` and
`recall`; there are no character-recognition or written build cards.

## 3. Source-based material versus newly authored practice

The lesson `explain` cards label the distinction explicitly.

**Source-based teaching material:**

- `以為` / `仲以為` / `添` / `呀` and the mother-and-son bedtime situation.
- Adjective reduplication with `哋` and the food/sensation vocabulary:
  hunger, sleepiness, refrigerator, fruit, spoiled food, discarding, crisp,
  sweet, and `又…又…`.
- `好 + verb + 啦`, `唔好`, `精神`, `如果唔係` / `唔係`, `囉`, and the
  coffee-and-sleep contrast.
- The three indefinite question-word patterns and their source examples
  `幾時都得`, `你鍾意咩嘢，就買咩嘢啦`, `你幾點起身，就幾點叫我啦`,
  `我冇去邊度`.

**Newly authored supplementary practice:**

- The exact wording of the adapted bedtime conversation and its food/advice
  continuation. These are source-based adaptations, not verbatim textbook
  transcriptions.
- Additional substitution, transformation, expansion and response drills.
- Supplementary examples such as `邊度都得`, `咩都得`, `我冇買咩嘢`,
  `我以為間舖頭已經閂門，原來仲開住`, and the open-ended oral tasks.

The original printed dialogue was not reproduced verbatim; the adaptation
preserves its teaching situation, vocabulary and structures.

## 4. Audio and lexicon

- 61 new vocabulary entries with contextual Jyutping and audio.
- 44 new sentence clips.
- Session 1’s 13 sentence clips preserved.
- 105 new clips this revision; 234 audio resources used by the active
  curriculum.
- Every `introduce`/`listen`/`recall` target in Sessions 2–6 resolves to
  audio; every recall card has complete answer audio.

Readings include `以為 ji5 wai4`, `仲以為 zung6 ji5 wai4`, `添 tim1`,
`餓餓哋 ngo6 ngo6 dei2`, `凍凍哋 dung3 dung3 dei2`,
`辣辣哋 laat6 laat6 dei2`, `重重哋 cung5 cung5 dei2`,
`雪櫃 syut3 gwai6`, `眼瞓 ngaan5 fan3`, `瞓唔着 fan3 m4 zoek6`,
`精神 zing1 san4`, `囉 lo1`, `幾時 gei2 si4` and `幾點 gei2 dim2`.

## 5. Characters and font

The 31 active lessons use **191 unique CJK characters**. The active set is
fully versioned. Ten characters remain metadata-only because Make Me a Hanzi /
hanzi-writer-data 2.0.1 has no stroke geometry: `㗎 佢 冇 咁 咗 哋 啲 喺 嚟 攰`.
No decomposition or stroke geometry was invented.

CantoFont was rebuilt:

```text
chars       724
glyphs      730
bytes       444,372
sha256      58c93b2fa8d4b2a723c40b13f901a5b589f6c4194b588ac4218c62b9c6cf2061
```

## 6. Validation

```text
lessons: 31  cards: 893  audio: 234  characters: 191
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
Session 2  36 cards  29 target-bearing  29 Jyutping  10 recall  10 with audio
Session 3  40 cards  35 target-bearing  35 Jyutping  11 recall  11 with audio
Session 4  38 cards  29 target-bearing  29 Jyutping  10 recall  10 with audio
Session 5  38 cards  29 target-bearing  29 Jyutping  10 recall  10 with audio
Session 6  40 cards  36 target-bearing  36 Jyutping  12 recall  12 with audio
```

## 7. Preview

The existing isolated preview on port 9466 was updated in place:

```text
URL          https://160.30.240.168:9466/student/
Auth         canto / test
Service      glon-fsi-preview.service
Root         /var/tmp/glon-fsi-fsi25-source-preview-web
Build        20261208-fsi25-source
Default      main-2 → unit-fsi-original-25
```

All six sessions were opened through their goals screens and first slides in a
headless browser with 0 page errors. The preview cache/build version was
bumped from `20261208-srs5` to `20261208-fsi25-source` so existing
service-worker caches reload the new lexicon, manifest, lessons and font.

## 8. Git contents

- five revised lesson files in `lessons/fsi-original-25/`
- updated `curriculum/clean-curriculum.json` and
  `data/curriculum-additions.json`
- `data/lexicon-additions.json` — 61 source-revision entries and six
  alignment sets
- `data/fsi25-06-corrections.json` — source-revision record
- active `characters/data/` set (191 active characters)
- `tools/canto-font-chars.txt` and `tools/canto-font-subset.sha256`

Session 1’s lesson file is unchanged. The earlier proposed Sessions 2–6
outline is superseded.

## 9. Not changed

- No application code or new teaching functionality.
- No production deployment or production Caddy change.
- No changes to accounts staging on `9456` or its database.
- The Glon runtime was not modified.
