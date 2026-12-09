# GL-CANTONESE-SPOKEN-NARRATION-03 — complete teaching pilot

Date: 2026-12-09
Preview build: **`20261208-narration-pilot-05`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

Application commit: **`2dd678e`**
Content commit: **`98a5021`**

The narration playback architecture from the prior pilots is unchanged.

---

## 1. Lesson

```text
Title          What are you drinking?
Unit           Narration pilot — spoken teaching
Lesson id      narration-pilot-01
Cards          28
```

Objectives:

- Use verb + 緊 for an ongoing action.
- Ask questions with 咩.
- Respond naturally to questions about what someone is drinking.
- Substitute tea, water and coffee in the same pattern.

## 2. Teaching sequence

| Cards | Stage |
|---|---|
| 1–5 | Present 我飲緊咖啡。, then break down 我 / 飲緊 / 咖啡 with bilingual narration |
| 6–9 | Repeat components aloud and reconstruct the complete sentence |
| 10–15 | Introduce 茶 and 水, then substitute within 我飲緊 ___ |
| 16–18 | Teach 你 / 咩 / 呀, present 你飲緊咩呀？, and contrast statement with question |
| 19–20 | English-to-Cantonese oral recall |
| 21–22 | Cantonese question → Cantonese response, with model-answer labels |
| 23 | Oral substitution with a Cantonese cue |
| 24 | Statement → question transformation |
| 25 | Short exchange introducing 都 |
| 26–28 | Answer, ask, and consolidate the pattern |

Every new word or construction is presented before a recall card tests it. No
unrelated expression is used as a demonstration.

## 3. Player additions

### Show cue

Audio-only stimuli now have an optional **Show cue** control. It reveals:

- the Chinese characters;
- contextual Jyutping;
- an English gloss of the stimulus.

It does not reveal the answer. It keeps the drill usable when narration is
disabled, audio is muted, or a clip fails.

### Answer labels

- `answerKind: exact` → **Answer**
- `answerKind: model` → **Model answer — one possible answer**

The labels come from the narration sidecar and do not enter the learning goals.

### Goals

The sidecar supplies explicit goals:

```text
Conversational
  Say what you are drinking.
  Ask what someone else is drinking.
  Respond naturally and swap tea, water or coffee.

Grammar
  Use verb + 緊 for an action happening now.
  Ask questions with 咩.
  Distinguish 我飲緊咖啡。 from 你飲緊咩呀？
```

Presentation labels such as “Example answer” are also stripped from
automatically generated goals.

### Presentation

- Header: **Main Unit 2 · Chapter 5 · Pilot**
- Goals screen: correct main unit, chapter and lesson title.
- Answer audio controls: **Play answer / Pause answer / Replay answer** and
  **Slow answer**.
- Narration control remains **Replay narration**.
- Mobile nav and answer controls fit their labels.

## 4. Audio and preloading

- English: `en-NZ-MollyNeural`, 48 kbps MP3.
- Cantonese: `zh-HK-WanLungNeural`.
- New Cantonese model clips: `我飲緊水。` and `我都飲緊咖啡。`.
- Component words reuse existing recordings where available.
- Current-card narration only is preloaded, capped at eight segments.
- Preload state is cleared on navigation.

Gap measurement with a test server adding one second to every audio response:

```text
Before preloading:  1,017 ms / 1,037 ms
After preloading:       2 ms /     3 ms
```

Final five-segment card: gaps of 2, 2, 3 and 2 ms.

## 5. Verification

Desktop 1280×800 and iPhone 13:

- all 28 cards render with narration;
- all four oral modes verified;
- Show cue displays Chinese, Jyutping and English without the answer;
- model and exact answer labels display correctly;
- answer hidden before reveal and played separately after reveal;
- Replay narration does not reveal the answer;
- narration disabled, mute, and failed-audio paths remain usable via the cue
  and text prompt;
- navigation interruption, generation-token protection and mute behaviour
  preserved;
- goals screen contains no “Example answer” label;
- no page errors or failed requests.

Validation:

```text
lessons: 50  cards: 1,679  audio: 459  characters: 403
findings: 34  errors: 0
```

## 6. Authoring guideline

The reusable sequence, source patterns, cue/answer metadata and QA checklist are
documented in:

`docs/design/GL-CANTONESE-NARRATION-AUTHORING-GUIDELINE.md`

## 7. Boundaries

- Preview only.
- No production changes.
- No `9456` engineering acceptance staging changes.
- No canonical runtime or frozen S1 changes.
- No narration generated for the rest of the curriculum.
