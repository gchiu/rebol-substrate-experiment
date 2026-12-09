# GL-CANTONESE-NARRATION-FINAL-CORRECTIONS

Date: 2026-12-09
Preview build: **`20261208-narration-final-01`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

Tooling/guideline commit: **`6aa1aa5`**
Content commit: **`8147df7`**

The latest card presentation improvements are preserved. No new card types,
player architecture, runtime or frozen S1 changes were introduced.

---

## 1. English narration is English-only

Every Chinese expression intended to be spoken is now a separate `yue:`
segment. English narration no longer contains Han characters.

Example:

```glon
narrate [ "en:The word for to drink is" "yue:飲。" "en:Add this marker after a verb to show the action is happening now." "yue:緊。" "en:Together they form the word for drinking." "yue:飲緊。" ]
```

Affected pilot cards were corrected and the English recordings regenerated.

## 2. Validator rule

Added `narration_english_han`:

- scans `narration/*.json`;
- finds any `lang: "en"` segment containing Han characters;
- reports an error and fails validation.

Verified by temporarily inserting Han text into an English segment: validation
returned exit 1 with `narration_english_han`. The real sidecar passes.

## 3. Jyutping on explanations

Chinese examples on explanation cards now carry contextual Jyutping:

- card 5 component breakdown;
- card 13 substitution frame;
- card 18 statement/question contrast;
- card 25 exchange;
- card 28 consolidation.

## 4. Role-play and personal answer

The pilot is now 30 cards:

- **card 29** — role-play both sides:
  `你飲緊咩呀？` → `我飲緊咖啡。`, then swap the drink;
- **card 30** — open-ended personal answer:
  “What are you actually drinking? Answer aloud in Cantonese.”

Both are `Practice:` cards and do not appear as grammar goals.

## 5. Redundant answer labels removed

The sidecar badge remains the single answer label:

```text
ANSWER
MODEL ANSWER — ONE POSSIBLE ANSWER
```

The revealed English gloss no longer repeats “Model answer:”. Model cards now
show plain meanings such as “I'm drinking coffee.” under the badge.

Card 26 is now a Cantonese question → response task, not an isolated
translation. Cards 21, 22 and 26 provide model responses for coffee, tea and
water.

## 6. Authoring guideline

`docs/design/GL-CANTONESE-NARRATION-AUTHORING-GUIDELINE.md` now covers:

- teach before testing;
- avoid reteaching established vocabulary;
- progressive and backward build-up for long expressions;
- 10–15 minutes per session rather than a rigid card count;
- preserving FSI oral structural drills;
- contextual tone changes;
- SRS enrolment policy;
- native-speaker audio approval before student release;
- validator-enforced versus authoring/review responsibilities.

## 7. Validation

```text
lessons: 50  cards: 1,681  audio: 459  characters: 403
findings: 34  errors: 0
```

Browser checks on desktop 1440×900 and iPhone 13:

- 30 cards render;
- presentation improvements retained;
- goals contain no “Example answer” labels;
- Show cue works;
- answer labels show once;
- role-play and personal-answer cards render;
- no page errors or failed requests.

## 8. Boundaries

- Educational preview only.
- No production or `9456` acceptance staging changes.
- No canonical runtime or frozen S1 changes.
- No whole-course narration generated.
