# GL-CANTONESE-CONTENT-03 — four-lesson staging installation

Date: 2026-12-07
Scope: staging content only. No application code, interpreter, teaching
instruction, presentation or production change.

Build: **`20261207-content03`**
Live site: **https://canto.tungjung.nz/student/**
Staging: **https://127.0.0.1:9446/student/** and
**https://160.30.240.168:9446/student/** (basic auth `canto` / `test`).

Status: Lessons 3–6 installed and verified in staging, then published to
production on 2026-12-07. Content-only deployment; application code is
unchanged.

---

## 1. Lessons

| Lesson | Title | Cards |
|---|---|---|
| `fsi-01-day-03` | Polite forms of address | 27 |
| `fsi-01-day-04` | Who am I? | 27 |
| `fsi-01-day-05` | Sorry and never mind | 21 |
| `fsi-01-day-06` | Your first conversation | 27 |

Curriculum order:

```text
fsi-01-day-01 Hello and goodbye
fsi-01-day-02 My surname
fsi-01-day-03 Polite forms of address
fsi-01-day-04 Who am I?
fsi-01-day-05 Sorry and never mind
fsi-01-day-06 Your first conversation
```

The supplied card text and order were used unchanged. No additional cards were
generated. Existing progress is keyed by stable lesson IDs and was not touched.

## 2. Lexical data

Required readings are present:

```text
先生 sin1 saang1       小姐 siu2 ze2        太太 taai3 taai2
李 lei5                 李太 lei5 taai3       係 hai6
唔 m4                   唔係 m4 hai6          對唔住 deoi3 m4 zyu6
唔緊要 m4 gan2 jiu3
```

Existing entries updated contextually:

- `w:cm-120` 先生 — gloss “Mr; gentleman”.
- `w:cm-119` 太太 — reading `taai3 taai2`, gloss “Mrs; wife”.
- `w:係` — “to be; am, is, are”.
- `w:陳小姐`, `w:李太`, `w:對唔住`, `w:唔緊要` — per-character glosses
  replaced; no whole-expression meanings remain on individual characters.

New entries added:

- `w:陳先生` (Mr Chan)
- `w:黃先生` (Mr Wong)
- `w:小姐` (Miss; young lady)
- `w:李` (Lee, surname)
- `w:唔係` (am not; is not; are not)

Per-character policy: no whole-expression meaning is assigned to a character.
Where no teacher-approved standalone gloss existed, the character gloss is
empty rather than invented. No historical etymology or mnemonic was generated.

**Pronunciation ambiguity:** the existing `w:cm-119` 太太 entry was
operator-authored with `taai3 taai3`; the supplied lesson requires
`taai3 taai2`. The reading is set to `taai3 taai2`, but the existing
`word-cm-119` recording is reused and may realise `taai3 taai3`. This is
reported rather than guessed at.

## 3. Audio

Eight genuinely missing clips were generated through the existing Azure
authoring pipeline (`tools/authoring/audio.py`):

```text
word-siu2-ze2    小姐
word-lei5        李
word-m4-hai6     唔係
fsi-01-03-p7     陳先生，你好。
fsi-01-04-p6     我係黃先生。
fsi-01-04-p7     我唔係李太。
fsi-01-04-p8     我唔係陳先生。
fsi-01-05-p6     對唔住，陳先生。
```

Generated usage: 39 characters for the month; no quota issue. Existing audio
was reused for titles, names, words and sentences (including `fsi-01-03-p2`
李太，早晨。 and `fsi-01-04-p1/p4`, `fsi-01-05-p3`, `fsi-01-02-p1/p2/p3`).

The lesson cards use empty audio fields for many words/phrases. The normal
student player resolves an empty audio field from the target text, so
manifest aliases are provided for every such target:

```text
先生 陳先生 黃先生 小姐 陳小姐 太太 李 李太 係 唔 唔係
對唔住 唔緊要
陳先生，你好。 李太，早晨。 我係黃先生。 我唔係李太。
我唔係陳先生。 對唔住，陳先生。
```

All aliases point to the generated or existing clip with matching text.

## 4. CantoFont

The updated lexicon and lessons use **no character outside the existing
CantoFont subset** (566 characters, 443 CJK). The subset was not regenerated;
the existing font file remains valid.

## 5. Verification

Harness: `/var/tmp/acct-r4-jsdom/content03-check.js`
Log: `/var/tmp/fsi-content03-check.log`

Result: **28 PASS, 0 FAIL**.

- Six-lesson curriculum order verified.
- Every card in Lessons 3–6 traversed and counted:
  `27/27`, `27/27`, `21/21`, `27/27`; all reached completion.
- Every audio value used on a card resolves through the manifest, and every
  referenced audio file exists.
- Representative actual playback checks passed for:
  - Lesson 3 先生 and 陳先生，你好。
  - Lesson 4 我係黃先生 and 我唔係李太 (answer audio).
  - Lesson 5 對唔住，陳先生 (answer audio).
  - Lesson 6 陳先生，你好 and 李太，早晨。
- Required lexicon readings and character-gloss policy verified.
- No browser errors or renderer crashes.

Additional log: `/var/tmp/fsi-content03-audio-check.js` (representative
playback).

## 6. Production publication

Published to **https://canto.tungjung.nz/student/** on 2026-12-07.

Live build: **`20261207-content03`**. Only content, lexicon/character data,
audio resources/manifest and the cache version changed. Application hashes
(`host.js`, `student/app.js`, `style.css`, `student/style.css`,
`card-engine.glon`) are identical before and after; the backend was not
restarted.

Pre-publication backup:

```text
/home/graham/glon-languages/backups/gl-languages-content03-20261207T204156Z/
  web.tar.gz                    72M  (verified)
  publishing-content.tar.gz     23M  (verified)
  SHA256SUMS
```

Live verification: `/var/tmp/fsi-content03-prod-check.log` — **28 PASS,
0 FAIL**. Every card in Lessons 3–6 was traversed and completed on the live
site (`27/27`, `27/27`, `21/21`, `27/27`); all audio references/files exist;
representative new audio played (`我係黃先生`, `對唔住，陳先生`,
`李太，早晨。`); the six-lesson curriculum and required readings verified.

Preserved: existing cloud row `fsi-01-day-01` remains `completed: 1`,
`last_slide: 15`, version 9; stable lesson IDs and all earlier learner
progress are unchanged. The 太太 `taai3 taai2` reading versus the reused
`word-cm-119` recording remains the only reported pronunciation ambiguity.

Approval: publication was explicitly requested by the operator.
