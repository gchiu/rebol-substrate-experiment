# GL-CANTONESE-INTERMEDIATE-NARRATION-REFERENCE-01

Date: 2026-12-09
Preview build: **`20261208-fsi25-reference-01`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

Application/build commit: **`4e1e779`**
Content commit: **`23a5372`**

The existing player is used without application logic changes. No runtime or
frozen S1 changes.

---

## 1. Lesson

`fsi-original-25-day-01` — **Although… still…**

The lesson identity is unchanged and the 40-card count is preserved, so
existing slide-index progress remains compatible.

It follows the FSI Lesson 25 Session 1 objectives:

- 雖然…但係… contrast;
- 仲係 “still” before the verb;
- 有時 “sometimes” before the predicate;
- producing the pattern in longer spoken turns.

The lesson assumes Mango Cantonese completion and does not reteach elementary
vocabulary such as 我, 好, 忙, 每日 or 練習.

## 2. Teaching sequence

```text
1–4     Introduce the pattern and the first sentence
4       Backward build-up: 練習廣東話。→ 每日都練習廣東話。→ 我每日都練習廣東話。→ full sentence
5–6     Listen and recall the sentence
7–9     仲係, second sentence, backward build-up
10–11   Listen and recall
12–14   有時, third sentence, backward build-up
15–16   Listen and recall
17–19   Fourth sentence and backward build-up
20      Listen and recall
21      Clause order, 仲係 and 有時 placement
22–25   Cantonese questions → model responses
26–27   Oral substitution
28–30   Oral transformation
31–33   Role-play both sides
34      Personal response task
35–38   English → Cantonese and final Cantonese responses
39–40   Consolidation and personal/role-play task
```

All 40 cards carry narration. The lesson uses conversational and grammatical
goals from the sidecar, not automatically generated labels.

## 3. Audio and narration

- English: `en-NZ-MollyNeural`.
- Cantonese: `zh-HK-WanLungNeural`.
- Existing sentence audio is reused for the four model sentences.
- New Cantonese audio:
  - four Cantonese questions for Cantonese-to-Cantonese drills;
  - substitution model “three years”;
  - substitution model “very tired”.
- English narration contains no Han characters; every spoken Chinese item is a
  separate `yue:` segment.
- Cues expose Chinese, Jyutping and English meaning without the answer.
- Model answers and exact answers are distinguished by answer-kind metadata.

## 4. Validation

```text
lessons: 50  cards: 1,681  audio: 447  characters: 403
findings: 34  errors: 0
```

The narration validator passed, including the `narration_english_han` rule.

Browser checks (desktop and iPhone 13, sequential navigation):

- 40 cards render;
- narration plays on presentation/build-up/listen cards;
- Cantonese questions and cues work;
- model/exact labels display once;
- goals contain no presentation labels;
- no page errors or failed requests;
- no horizontal overflow;
- CantoFont and the latest teaching-slide presentation retained.

## 5. Boundaries

- Educational preview only.
- No production or `9456` acceptance staging changes.
- No canonical runtime or frozen S1 changes.
- No whole-course narration generated.
- The remaining curriculum is not converted.
