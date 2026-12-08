# GL-CANTONESE-INTERMEDIATE-05 — FSI Lesson 28

Date: 2026-12-08
Base content commit: **`7a4458b`**
Build: **`20261208-fsi28-source`**
Tag: **`gl-cantonese-intermediate-05`**

Preview only: **https://160.30.240.168:9466/student/** (`canto` / `test`).
No production deployment, runtime change, application-code change or accounts
staging change on `9456`.

---

## 1. Source

The chapter follows the original **FSI Cantonese Basic Course, Volume 2
(1970), Lesson 28, printed pages 282–307**. The source conversation takes place
at the door: a postman brings a registered letter while the amah is alone. She
cannot sign, her chop has been locked up by the boss and she has no key, so the
postman suggests that the boss collect the letter himself.

The source was obtained from the public Internet Archive copy of the FSI
student text. The FSI romanization was transcribed into modern traditional
Chinese with contextual Jyutping; it was not copied as romanization.

### Source-page mapping

| Session | Title | Cards | Source pages / sections |
|---|---|---:|---|
| 1 | The registered letter | 45 | 282–287 Buildup and Recapitulation |
| 2 | As long as, as soon as, take and verb | 43 | 288, 290–291; Drills 1, 3, 16 |
| 3 | Aside from and except | 43 | 288–289; Drills 10–12, 18 |
| 4 | Unless and only if | 43 | 289–290; Drills 5–9 |
| 5 | Better plans and messages | 43 | 290; Drills 2, 13–15, 17 |
| 6 | Listening and saying it | 43 | 304–307 Say it in Cantonese; vocabulary checklist |

## 2. Chapter and curriculum

**FSI 28 — The registered letter** is Chapter 4 under Upper-Intermediate
Cantonese, after FSI 25, FSI 26 and FSI 27. FSI source numbering remains
distinct from daily session numbering.

```text
FSI 25 — Complex conversational patterns   6 sessions, 232 cards (preserved)
FSI 26 — Hiring a cook                    6 sessions, 253 cards (preserved)
FSI 27 — Comparing languages              6 sessions, 245 cards (preserved)
FSI 28 — The registered letter            6 sessions, 260 cards
Beginner curriculum                       24 lessons (preserved)
Active curriculum                         49 lessons, 1,651 cards
```

Each session has 43–45 cards. The chapter prioritises spoken Cantonese,
listening comprehension, oral recall and productive sentence construction.
Literacy remains optional.

## 3. Source-based material versus newly authored practice

The lesson `explain` cards distinguish the two.

**Source-based material:**

- The amah and postman scene: registered letter, signing, illiteracy, chop,
  key, drawer and collecting the letter at the post office.
- `只要……就` as long as; `一……就` as soon as; `將 O V` take the object and
  verb it.
- `除咗……之外` aside from/except, with `仲有`, `都` and non-question question
  words.
- `除非` unless/only if, with `先`, `唔係` and the single-clause afterthought.
- `不如……啦` it would be better; letters, telegrams, long-distance calls,
  replies and `收到……未呀`.
- Say it in Cantonese prompts and vocabulary checklist.

**Newly authored supplementary practice:**

- Additional substitution and expansion combinations.
- Selected modern examples and Session 6 role-play.
- Open-ended oral tasks and cross-lesson integration tasks.

The printed FSI dialogue was not reproduced verbatim. The adaptation preserves
the source teaching situation, vocabulary, structures and drill sequence.
Modern traditional characters and contextual Jyutping replace the original FSI
romanization.

## 4. Lexicon and audio

- 181 new lexicon entries, all with contextual Jyutping and audio.
- 160 new word clips and 79 new sentence clips.
- 453 audio resources used across the active curriculum.
- Every `introduce`/`listen`/`recall` target in FSI 28 has audio; every recall
  card has complete answer audio.

Session alignment counts:

```text
Session 1  42   Session 2  39   Session 3  39
Session 4  39   Session 5  39   Session 6  39
```

## 5. Characters and font

The 49 active lessons use **403 unique CJK characters**. Seventy-three characters
are newly active: fifty-one character files were built, and the other
twenty-two already existed in the source character data.

Seventeen characters remain metadata-only because Make Me a Hanzi /
hanzi-writer-data 2.0.1 has no stroke geometry:

```text
㗎 佢 冇 咁 咗 哋 啱 啲 喺 嗰 嗱 噃 搵 攞 嚟 諗 攰
```

No decomposition or stroke geometry was invented.

CantoFont was rebuilt:

```text
chars       887
glyphs      893
bytes       563,356
sha256      ec4697a802a65f4ab9c51900453345065d3bf6ed7ebaf442d26b4281184965de
```

## 6. Validation

```text
lessons: 49  cards: 1,651  audio: 453  characters: 403
findings: 34  errors: 0
```

The 34 findings are expected informational items: 17 missing decompositions
and 17 no-geometry characters. Unihan supplies the Mandarin readings for `搵`
and `攞`. The HTTP gate is run against a temporary loopback static
server.

Per-session audit:

```text
Session 1  45 cards  42 target-bearing  42 Jyutping  14 recall  14 with audio
Session 2  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
Session 3  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
Session 4  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
Session 5  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
Session 6  43 cards  39 target-bearing  39 Jyutping  13 recall  13 with audio
```

## 7. Preview

The existing isolated preview on port 9466 is updated in place:

```text
URL          https://160.30.240.168:9466/student/
Auth         canto / test
Service      glon-fsi-preview.service
Root         /var/tmp/glon-fsi-fsi28-preview-web
Build        20261208-fsi28-source
Default      main-2 → unit-fsi-original-28
```

All six FSI 28 sessions are opened through their goals screens and first slides
in a headless browser. FSI 25, FSI 26 and FSI 27 remain available in the same
preview.

## 8. Git contents

- six new lesson files in `lessons/fsi-original-28/`
- `lessons/fsi-original-28/README.md`
- updated curriculum files (49 lessons)
- `data/lexicon-additions.json` — new entries and six alignment sets
- `data/fsi28-corrections.json`
- active `characters/data/` set (403 characters)
- updated font character list and checksum
- Report: this document

## 9. Not changed

- No runtime, application code or new teaching functionality.
- No production deployment or production Caddy change.
- No changes to accounts staging on `9456` or its database.
- All 43 existing lessons and 1,391 cards are preserved.
