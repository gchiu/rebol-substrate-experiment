# Cantonese narration authoring guideline

Date: 2026-12-10
Applies to: narrated beginner and intermediate lessons using the optional
`narrate` directive and narration sidecar.

---

## 1. Teaching sequence

Use this order for a new spoken pattern:

1. **Present the complete sentence.** English meaning → Cantonese audio →
   Cantonese text with contextual Jyutping.
2. **Break it down.** Narrate each component bilingually, then show the
   component with Jyutping. For a long sentence, build backward from the end.
3. **Repeat the components.** Short recall cards for each new word or
   construction.
4. **Reconstruct the sentence.** Ask for the complete sentence without a
   breakdown.
5. **Introduce new vocabulary.** Present each new item before any substitution
   drill uses it.
6. **Practise substitution.** Keep the frame constant and change one slot.
7. **Present the question form.** Teach every new question word and particle
   before the learner must answer.
8. **Explain the grammar contrast.** Compare statement and question explicitly,
   in plain English, with examples rather than grammatical terminology.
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

### Beginner and intermediate strategies

| | Beginner | Intermediate |
|---|---|---|
| New vocabulary | Present almost every word separately before it appears. | Assume Mango-level everyday vocabulary; gloss only new or low-frequency items. |
| Sentence length | Short frames, one new pattern at a time. | Long two-clause sentences, with backward build-up where needed. |
| Explanation | Concrete labels and one contrast. | Plain-English contrast, examples, and one natural-speech note. |
| Drills | Repetition and substitution with strong modelling. | Varied, source-based response, transformation and combining drills. |
| Subject | Keep the subject visible. | Teach natural omission of a repeated subject in the second clause. |
| Output | Echo, then substitution. | Cantonese question → Cantonese answer; explain, combine, transform, role-play. |
| Session size | 12–20 cards for a new pattern. | 20–28 cards, still 10–15 minutes of learner time. |

### Accessible teaching for older learners

Older learners and classroom projection make working memory a teaching
constraint, not a target skill. The target language should be challenging; the
process of learning it should not be. Apply these rules to every narrated
lesson:

1. **Show the complete task in the learner’s home language.** Do not use a
   generic instruction such as “Combine the two statements into one contrast.”
   Write the whole task and every source item.
2. **Keep the task visible throughout the exercise**, including after the
   narration has finished. The task prompt is not a transient subtitle.
3. **Narrate the same instructions aloud**, so the learner receives the task
   both visually and aurally.
4. **Show all necessary source statements and instructions** for translation,
   substitution and transformation. Do not make the learner hold a source
   sentence in working memory while constructing the answer.
5. **Keep the Cantonese model answer and its Jyutping hidden until reveal.**
   The prompt may contain a frame or a cue, but never the complete answer.
6. **Allow unlimited thinking time and unrestricted replay.** Do not add a
   countdown, auto-advance or one-play limit. The existing replay control must
   remain available.
7. **Reserve audio-only Cantonese stimuli** for exercises that specifically
   develop listening comprehension or natural conversational responses.
   Provide optional visual assistance (a cue) where it helps.
8. **Use large, readable typography** suitable for older learners and classroom
   projection. The task prompt, source statements and answer should remain
   legible without zooming.
9. **Do not hardcode English as the home language.** The prompt and
   instructions are authored content, translated for the learner’s home
   language. The engine must not assume English or add an English-only UI.

#### Complete-task prompt pattern

For a combining drill, the prompt itself carries the task and both source
statements:

```text
Combine these two statements into one sentence with 雖然…但係…
(although… but…).

1. It is raining today.
2. We still want to go out.

Take your time. Replay the narration if you need it.
```

The Cantonese source statements are played in the narration and may be shown
in an optional cue with Jyutping. The combined sentence and its Jyutping stay
hidden until **Show answer**. The same pattern applies to substitution:

```text
Change the sentence by substituting “three years” for “two years”.

Source: Although I have studied Cantonese for two years, sometimes I still
cannot understand.

New word: three years.
```

For a listening-response drill, the complete task can say what the learner
will hear and what to do, while the Cantonese question remains the audio
stimulus:

```text
Listen to the question and answer aloud in Cantonese.

Question: “You’re so busy — do you still practise Cantonese?”

Take your time. Replay the question if you need it.
```

### Session budget and scaling

Target **10–15 minutes of learner time**, including thinking and spoken
responses, not merely the sum of audio playback. A new pattern usually needs
12–20 cards at beginner level or 20–28 cards at intermediate level. A review or
substitution session may need only 8–12. Skip presentation and component-recall
stages when the vocabulary is already established.

**Do not force an FSI chapter into a fixed number of sessions.** Determine the
session count from the source material and the study-time budget. A dense
chapter may need seven or eight sessions; a short chapter may need four. No
important source teaching objective should disappear merely to meet a
predetermined count.

### Long expressions

For a long sentence, use progressive or backward build-up from the end,
including the first clause:

```text
瞓唔著。 → 但係瞓唔著。 → 雖然眼瞓，但係瞓唔著。
```

Keep the final complete model in one audio segment.

### Source drills

The original FSI manual is the authoritative curriculum, not merely a source of
grammatical topics. Preserve the original FSI oral structural drills:
expansion, substitution, transformation, response, stimulus-response,
combining and alteration.

- Use the original FSI sentence pairs (for example Lesson 25 Drill 12), not a
  small set of invented sentences repeated many times.
- Vary the sentences so the learner applies the pattern rather than reciting
  one model.
- You may modernise a dated item (for example `唔畢得業` → `畢唔到業`,
  `工人` → `家傭`) when you mark the source form.
- The card prompt must state the complete task in the learner’s home language,
  including both source statements for a combining drill and the source
  sentence plus the substitution item for a substitution drill.
- Narration should speak the same task, then present the stimulus, then leave
  the response hidden until reveal.

### Source coverage map

Before authoring an FSI chapter, map the whole chapter:

- Basic Conversation sections and their line numbers;
- grammar notes;
- every numbered drill;
- listening exercises;
- Say It in Cantonese prompts;
- the proposed Glon session for each item.

Record the map in a dated design document. Each session should contain a
coherent Basic Conversation chunk, the relevant unfamiliar vocabulary, the
associated grammar note, and actual oral practice of the corresponding FSI
drill. Do not replace the Basic Conversation with an unrelated invented
dialogue.

## 2. Lesson source pattern

```glon
lesson-title: "What are you drinking?"
lesson-objective: "Use verb + 緊 for ongoing actions, ask questions with 咩, answer naturally, and substitute drinks."

cards: reduce [
  explain "飲 (jam2) means 'to drink'. Add 緊 (gan2) to show an action happening now."
  narrate [ "en:This verb means to drink." "yue:飲。" "en:Add the suffix that marks an action in progress." "yue:緊。" "en:Together they describe an action happening now." "yue:飲緊。" ]

  recall "Say: I'm drinking coffee." "我飲緊咖啡。" "I'm drinking coffee." "我飲緊咖啡。"
  narrate [ "en:Say: I'm drinking coffee." ]

  recall "Listen to the question and answer aloud in Cantonese. Question: What are you drinking? Take your time; replay the question if you need it." "我飲緊咖啡。" "I'm drinking coffee." "我飲緊咖啡。"
  narrate [ "en:Listen to the question and answer aloud in Cantonese. Question: What are you drinking? Take your time. Replay the question if you need it." "yue:你飲緊咩呀？" "en:Answer in Cantonese. Take your time." ]
]
```

- `narrate` attaches to the preceding card and creates no slide.
- English segments use `en:`; Cantonese segments use `yue:`.
- Keep the model answer out of the pre-reveal narration plan.
- Use `explain` cards for presentation and contrast; use `recall` for oral
  production.
- Put every Chinese expression that is meant to be heard in its own `yue:`
  segment. Never write “`en:飲 means to drink.`” or “`en:Add 緊…`”.
- Show contextual Jyutping for every displayed Chinese example, including
  explanation, build and role-play cards.

## 3. Narration sidecar metadata

The build step adds optional metadata per slide:

```json
{
  "slide": 21,
  "segments": [
    { "lang": "yue", "text": "你飲緊咩呀？", "audio": "nar-yue-..." },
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

Use `cue` when the stimulus is audio-only or when optional visual assistance
helps a listening-response task. The player shows **Show cue**, which reveals
the Chinese characters, Jyutping and English meaning of the stimulus without
revealing the answer. The cue is optional assistance; the complete task must
already be visible in the prompt.

- **A cue must never contain the target answer.** If the task is “ask whether
  the other person still practises”, the cue is the English instruction, not
  the question the learner must produce. Role-play, translation and
  English-prompt production cards normally need no cue.
- For a combining drill, the cue may show the two Cantonese source statements
  with Jyutping. The prompt already shows their home-language meaning and the
  complete task.
- For a listening-response drill, the cue may show the Cantonese question with
  Jyutping and English. The prompt states what the learner will hear and what
  to do.
- For a substitution drill, the prompt shows the source sentence and the
  substitution item; the cue may show the Cantonese source and Jyutping. It
  must not show the transformed sentence.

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

### Natural spoken replies

Response drills should model a natural short reply, not only a full recital.
For example:

```text
你咁忙，仲有冇練廣東話呀？
有呀，雖然好忙，但係我每日都練。
```

State in the explanation that the first word (`有呀`, `係呀`, `唔係呀`) is the
natural conversational opener. A complete sentence is still acceptable as a
drill answer.

### Subject omission

When the subject is the same in both clauses, Cantonese usually drops it in the
second clause:

```text
雖然我好忙，但係我每日都練。      (full, drill form)
雖然好忙，但係我每日都練。        (natural, second subject dropped)
```

Teach this explicitly at intermediate level. Do not imply that the subject must
always be repeated.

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
- **Never put Han characters in an `en:` segment.** Every Chinese expression
  that is meant to be heard must have its own `yue:` segment. The validator
  rejects `narration_english_han`.
- Apply contextual tone changes in both Jyutping and audio:
  - `咁` is **gam2** for manner, “such” and “then” (`咁做 gam2 zou6`,
    `咁嘅工 gam2 ge3 gung1`, `咁，你要… gam2`);
  - `咁` is **gam3** only for degree (`咁多 gam3 do1`, `咁靚 gam3 leng3`);
  - reduplicated adjectives take the changed second tone:
    `餓餓哋 ngo6 ngo2 dei2`, `凍凍哋 dung3 dung2 dei2`,
    `辣辣哋 laat6 laat2 dei2`, `重重哋 cung5 cung2 dei2`;
  - the second syllable keeps its ordinary tone after tones 1 and high falling.
- English narration and Cantonese examples must use distinct voices.
- Native-speaker approval of generated audio is required before student
  release. Unapproved TTS is suitable for a pilot, not for bulk release.

## 5. FSI session template

For an FSI chapter, a session normally contains:

1. a coherent Basic Conversation chunk, with context and build-up;
2. the unfamiliar vocabulary needed for that chunk;
3. one grammar note (or a closely related pair of notes);
4. the original FSI drill that practises that note, using its own sentence
   pairs and varied items;
5. a short Say It in Cantonese or personal-response task.

Do not teach a grammar note in isolation from the Basic Conversation. Do not
cover the Basic Conversation only in a final review session. Where the source
order puts a pattern later, a session may present the Basic Conversation line
first and teach the note immediately after it.

## 6. Spaced repetition

Define SRS enrolment deliberately:

- Enrol complete sentence frames and contrastive forms.
- Do not enrol single-word component cards such as “Say: I.” unless the word
  is independently useful.
- Enrol audio-only question → response drills as listening/production items.
- Keep role-play and personal-answer tasks out of automatic SRS unless a stable
  model answer exists.
- Preserve stable lesson identifiers and slide order where the semantic
  content is unchanged. Document any migration when a repurposed lesson can no
  longer resume at the old slide number.

## 7. Validator coverage

The content validator enforces:

- lesson bundle parsing and card counts;
- audio resource existence and resolution;
- lexicon Jyutping, gloss and character entries for target surfaces;
- character data availability and metadata;
- narration plans parse and load;
- **no Han characters inside English narration segments**;
- HTTP availability of deployed resources when a base URL is supplied.

It does **not** enforce taught-before-tested sequencing, cue presence, SRS
policy, native-speaker approval or pedagogical quality. Those remain authoring
and review responsibilities.

## 8. QA checklist

- Every new word is taught before it appears in a recall card.
- Established vocabulary is not retaught without need.
- Long expressions use progressive or backward build-up, including the first
  clause.
- The session is sized for 10–15 minutes, including spoken responses.
- The session contains a coherent Basic Conversation chunk, not an unrelated
  invented dialogue.
- Original FSI drills and sentence pairs are used, with varied items.
- Every audio-only stimulus has a cue.
- **No cue and no prompt contains the target answer.**
- The complete task is written in the learner’s home language, including every
  source statement needed for translation, substitution or transformation.
- The task remains visible after the narration finishes.
- The same task is narrated aloud.
- The Cantonese answer and its Jyutping are hidden until reveal.
- There is no countdown, auto-advance or one-play limit; replay is available.
- Audio-only Cantonese is reserved for listening comprehension or natural
  conversational responses, with optional visual assistance.
- Task text and source statements use large, projection-readable typography.
- The engine does not hardcode English as the home language.
- Every open-ended answer is labelled `model`; exact answers are `exact`.
- Natural short replies and subject omission are taught where appropriate.
- Narration disabled, mute, and failed-audio paths remain usable.
- Answer is absent before reveal and plays separately after reveal.
- Navigation stops narration.
- Mobile “Show answer” and answer controls fit their labels.
- Goals screen shows only explicit grammar and conversational goals.
- No Han characters occur in `en:` narration segments.
- Contextual tone changes have native-speaker confirmation.
- Generated audio has native-speaker approval before release.
- Validator reports zero errors.
