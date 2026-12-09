# Cantonese narration authoring guideline

Date: 2026-12-09
Applies to: narrated beginner and intermediate lessons using the optional
`narrate` directive and narration sidecar.

---

## 1. Teaching sequence

Use this order for a new spoken pattern:

1. **Present the complete sentence.** English meaning → Cantonese audio →
   Cantonese text with Jyutping.
2. **Break it down.** Narrate each component bilingually, then show the
   component with Jyutping.
3. **Repeat the components.** Short recall cards for each new word or
   construction.
4. **Reconstruct the sentence.** Ask for the complete sentence without a
   breakdown.
5. **Introduce new vocabulary.** Present each new item before any substitution
   drill uses it.
6. **Practise substitution.** Keep the frame constant and change one slot.
7. **Present the question form.** Teach every new question word and particle
   before the learner must answer.
8. **Explain the grammar contrast.** Compare statement and question explicitly.
9. **English → Cantonese recall.** The English cue asks for the Cantonese
   sentence.
10. **Cantonese → Cantonese response.** Play the question only; the learner
    answers before reveal.
11. **Substitution and transformation.** Use a Cantonese stimulus plus a
    Cantonese cue or a transformation instruction.
12. **Consolidate.** Short exchange with a model answer, then free practice.

**Rule:** every unfamiliar word and construction is taught before it is tested.
Do not reteach vocabulary the learner already knows unless it is needed for the
new pattern. Do not use unrelated expressions merely to demonstrate a feature.

### Session budget and scaling

Target **10–15 minutes of learner time**, not a fixed card count.  A new pattern
usually needs 12–20 cards; a review or substitution session may need only 8–12.
Skip presentation and component-recall stages when the vocabulary is already
established.

### Long expressions

For a long sentence, use progressive or backward build-up:

```text
咖啡。 → 飲緊咖啡。 → 我飲緊咖啡。
```

Right-to-left chunking is especially useful for the long FSI dialogue lines.
Keep the final complete model in one audio segment.

### Source drills

Preserve the original FSI oral structural drills: expansion, substitution,
transformation, response, combining and alteration.  Narration should present
the stimulus, then leave the response hidden until reveal.

## 2. Lesson source pattern

```glon
lesson-title: "What are you drinking?"
lesson-objective: "Use verb + 緊 for ongoing actions, ask questions with 咩, answer naturally, and substitute drinks."

cards: reduce [
  explain "飲 (jam2) means 'to drink'. Add 緊 (gan2) to show an action happening now."
  narrate [ "en:飲 means to drink." "yue:飲。" "en:Add 緊 after a verb to show the action is happening now." "yue:飲緊。" ]

  recall "Say: I'm drinking coffee." "我飲緊咖啡。" "I'm drinking coffee." "我飲緊咖啡。"
  narrate [ "en:Say: I'm drinking coffee." ]

  recall "Listen and answer in Cantonese." "我飲緊咖啡。" "Model answer: I'm drinking coffee." "我飲緊咖啡。"
  narrate [ "yue:你飲緊咩呀？" "en:Answer in Cantonese." ]
]
```

- `narrate` attaches to the preceding card and creates no slide.
- English segments use `en:`; Cantonese segments use `yue:`.
- Keep the model answer out of the pre-reveal narration plan.
- Use `explain` cards for presentation and contrast; use `recall` for oral
  production.

## 3. Narration sidecar metadata

The build step adds optional metadata per slide:

```json
{
  "slide": 21,
  "segments": [
    { "lang": "yue", "text": "你飲緊咩呀？", "audio": "你飲緊咩呀？" },
    { "lang": "en",  "text": "Answer in Cantonese.", "audio": "nar-en-..." }
  ],
  "cue": {
    "text": "你飲緊咩呀？",
    "jyutping": "nei5 jam2 gan2 me1 aa3",
    "english": "What are you drinking?"
  },
  "answerKind": "model"
}
```

### Cue

Use `cue` when the stimulus is audio-only. The player shows **Show cue**, which
reveals the Chinese characters, Jyutping and English meaning of the stimulus
without revealing the answer. This keeps the drill usable when narration is
disabled, audio is muted, or a clip fails.

### Answer kind

- `exact` — the task has one intended answer; the reveal is labelled
  **Answer**.
- `model` — several answers are natural; the reveal is labelled
  **Model answer — one possible answer**.

Never build learning objectives from presentation labels such as
“Example answer”. The sidecar may supply explicit goals:

```json
"goals": {
  "conversational": [
    "Say what you are drinking.",
    "Ask what someone else is drinking."
  ],
  "grammar": [
    "Use verb + 緊 for an action happening now.",
    "Ask questions with 咩."
  ]
}
```

## 4. Narration rules

- English narration explains; Cantonese narration models.
- Use a New Zealand or British English narrator and a distinct Cantonese
  speaker.
- Do not translate an audio substitution cue into English inside the narration.
- Do not narrate the answer before reveal.
- Keep answer playback separate from narration playback.
- Preload only the current card’s narration (maximum eight segments).
- Reuse existing Cantonese recordings when the text matches.
- Compress English narration as MP3; use normalised WAV for answer clips that
  the content validator treats as card audio.
- **Never put Han characters in an `en:` segment.**  Every Chinese expression
  that is meant to be heard must have its own `yue:` segment.  The validator
  rejects `narration_english_han`.
- Apply contextual tone changes in both Jyutping and audio.  Examples:
  `咁做` is `gam2 zou6` for “do it this way”; reduplicated adjectives take the
  changed second tone (`餓餓哋 ngo6 ngo2 dei2`).  Such changes require
  native-speaker confirmation.
- English narration and Cantonese examples must use distinct voices.
- Native-speaker approval of generated audio is required before student
  release.  Unapproved TTS is suitable for a pilot, not for bulk release.

## 5. Spaced repetition

Define SRS enrolment deliberately:

- Enrol complete sentence frames and contrastive forms.
- Do not enrol single-word component cards such as “Say: I.” unless the word
  is independently useful.
- Enrol audio-only question → response drills as listening/production items.
- Keep role-play and personal-answer tasks out of automatic SRS unless a stable
  model answer exists.

## 6. Validator coverage

The content validator enforces:

- lesson bundle parsing and card counts;
- audio resource existence and resolution;
- lexicon Jyutping, gloss and character entries for target surfaces;
- character data availability and metadata;
- narration plans parse and load;
- **no Han characters inside English narration segments**;
- HTTP availability of deployed resources when a base URL is supplied.

It does **not** enforce taught-before-tested sequencing, cue presence, SRS
policy, native-speaker approval or pedagogical quality.  Those remain authoring
and review responsibilities.

## 7. QA checklist

- Every new word is taught before it appears in a recall card.
- Established vocabulary is not retaught without need.
- Long expressions use progressive or backward build-up.
- The session is sized for 10–15 minutes, not a fixed card count.
- Every audio-only stimulus has a cue.
- Every open-ended answer is labelled `model`; exact answers are `exact`.
- Narration disabled, mute, and failed-audio paths remain usable.
- Answer is absent before reveal and plays separately after reveal.
- Navigation stops narration.
- Mobile “Show answer” and answer controls fit their labels.
- Goals screen shows only explicit grammar and conversational goals.
- No Han characters occur in `en:` narration segments.
- Contextual tone changes have native-speaker confirmation.
- Generated audio has native-speaker approval before release.
- Validator reports zero errors.
