# Summary — recall modes and spoken narration design

Date: 2026-12-09
Status: design investigation only. No application, runtime, lesson-content or
frozen-S1 changes were made for either report.

---

## 1. Recall implementation and the four teaching modes

### Existing recall

`recall` is a four-field ordered-card instruction:

```glon
recall "English prompt" "Cantonese model" "English translation" "answerAudio"
```

- The visible cue is English text.
- The Cantonese model, translation and answer audio stay hidden until reveal.
- There is no prompt-audio field.
- Self-assessment is only `I remembered it` / `Show the answer`.
- The recently approved recall UX correction supplies reveal-driven answer
  playback, a labelled replay control and navigation interruption.

### Can the four modes be composed from existing cards?

| Mode | Existing cards | Result |
|---|---|---|
| 1. English text → spoken Cantonese | `recall` | Native fit |
| 2. Cantonese audio → spoken Cantonese | `listen` then `recall` | Works as two cards; stimulus is on the previous card |
| 3. Cantonese audio + substitution cue | `listen` + optional cue `listen` + `recall` | Works as two or three cards; cue is separated from the response |
| 4. Cantonese audio + transformation instruction | `listen` + `recall` | Works as two cards; instruction is not attached to the stimulus |

The composable form needs no application changes and is fully backward
compatible, but it is not one atomic oral-response cycle. It doubles or
triples card count and weakens the link between the stimulus and the response.

### Separate `respond` instruction

A minimal single-card form was proposed:

```glon
respond "stimulus" "stimulusAudio" "instruction" "cueAudio" "model" "english" "answerAudio"
```

Examples:

```glon
respond "你飲緊咩呀？" "fsi25-q1" "Answer aloud in Cantonese." "" "我飲緊咖啡。" "I'm drinking coffee." "fsi25-a1"

respond "我飲緊咖啡。" "fsi25-s1" "Substitute the cued word for 'coffee'." "fsi25-cue-tea" "我飲緊茶。" "I'm drinking tea." "fsi25-a2"

respond "我飲緊咖啡。" "fsi25-s1" "Turn it into a question about what you are drinking." "" "你飲緊咩呀？" "What are you drinking?" "fsi25-a3"
```

`respond` gives one atomic card with Cantonese stimulus, optional cue audio,
English instruction, hidden model answer and complete answer audio. It needs
parser, card-engine, host and test changes; it is additive and does not alter
existing lessons.

### Recommendation from that report

- Keep `recall` unchanged for mode 1.
- Use `listen` + `recall` for an immediate pilot if no release is available.
- Add a separate `respond` instruction in the next coordinated application
  release for FSI-style oral drills.
- Do not overload `recall` with optional stimulus fields.
- No speech recognition or automatic pronunciation grading.

---

## 2. Spoken narration design

### Goal

Match the Mango-style teaching loop: narrate instructions, prompts,
explanations and examples in English, play Cantonese examples, repeat the
current teaching sequence on demand, and keep hidden answers silent until
reveal.

### Minimal design

Use an optional narration plan attached to the preceding card, not a new card
type. The proposed authoring directive is:

```glon
recall "Answer aloud in Cantonese." "我飲緊咖啡。" "I'm drinking coffee." "fsi25-a1"
narrate [ "yue:你飲緊咩呀？" "en:Answer aloud in Cantonese." ]
```

`narrate` would:

- attach to the previous card and create no slide;
- hold an ordered list of `lang:text` segments;
- resolve each segment to an existing or generated audio resource;
- be optional, so every existing lesson remains valid and progress identifiers
  do not shift.

At build time the block becomes a sidecar plan keyed by lesson and slide:

```json
{
  "fsi-original-25-day-01": {
    "17": {
      "segments": [
        { "lang": "yue", "text": "你飲緊咩呀？", "audio": "fsi25-q1" },
        { "lang": "en",  "text": "Answer aloud in Cantonese.", "audio": "nar-en-..." }
      ]
    }
  }
}
```

### Playback behaviour

- On card entry, play the ordered segments automatically when narration is
  enabled, audio is not muted, and the browser permits playback.
- If autoplay is blocked, show a prominent **Play narration** control.
- Provide **Replay narration** to restart the current sequence.
- On reveal, stop narration and play the answer audio separately.
- Never include the hidden answer in the pre-reveal narration plan.
- On `next`, `prev`, goals or any route change, stop the current clip and clear
  the queue; use a generation token so an old `ended` event cannot start the
  next card.
- Reuse the existing recall UX answer playback and replay path.

### The four modes with narration plus `recall`

Mode 1:

```glon
recall "What are you drinking?" "我飲緊咖啡。" "I'm drinking coffee." "fsi25-a1"
narrate [ "en:What are you drinking?" ]
```

Mode 2:

```glon
recall "Answer aloud in Cantonese." "我飲緊咖啡。" "I'm drinking coffee." "fsi25-a1"
narrate [ "yue:你飲緊咩呀？" "en:Answer aloud in Cantonese." ]
```

Mode 3:

```glon
recall "Substitute the cued word for 'coffee'." "我飲緊茶。" "I'm drinking tea." "fsi25-a2"
narrate [ "yue:我飲緊咖啡。" "yue:茶" "en:Now say it with tea." ]
```

Mode 4:

```glon
recall "Turn it into a question about what you are drinking." "你飲緊咩呀？" "What are you drinking?" "fsi25-a3"
narrate [ "yue:我飲緊咖啡。" "en:Turn it into a question about what you are drinking." ]
```

This supports Cantonese-to-Cantonese response, substitution and transformation
drills without requiring a new `respond` instruction. The visible cue remains
English, so Chinese literacy is not required.

### Explanation narration

```glon
explain "Use 咁 to mean 'this way'."
narrate [ "en:Use 咁 to mean this way." "yue:咁做啦。" "en:Do it this way." ]
```

For existing explanations that contain Chinese examples, a build tool can split
the text into English narration and `yue:` example segments. That also gives
non-readers access to explanation content that currently has no audio.

### Generation and reuse

Extend the existing Azure workflow rather than using live TTS during study:

- English narration voice: for example `en-US-AvaNeural`.
- Cantonese examples: existing `zh-HK-WanLungNeural`.
- Generate one clip per segment during content preparation.
- Deduplicate English segments by normalised text + voice, so repeated
  instructions are reused across lessons.
- Reuse existing Cantonese target audio when the example text matches.
- Store narration entries in the existing manifest with `lang`,
  `kind: narration`, `textHash`, voice and generation metadata.

### Storage and cost estimate

Active curriculum: 49 lessons, 1,651 cards.

Candidate narration text:

| Source | Strings | Unique | Unique characters |
|---|---:|---:|---:|
| Explanations | 200 | 200 | 25,286 |
| Recall prompts | 520 | 409 | 14,002 |
| Introduce/listen English | 875 | 450 | 13,775 |
| **Total** | **1,595** | **766** | **42,289** |

At roughly 14 English characters/second:

```text
unique narration        ≈ 50 minutes
WAV 24 kHz/16-bit mono  ≈ 145 MB
without deduplication   ≈ 84 minutes / 242 MB
```

Cantonese examples in explanations are small:

```text
≈ 215 short runs, 643 unique characters
≈ under 1 minute, ≈ 2 MB WAV
```

Current audio is already about 160 MB. Full WAV narration would nearly double
it. Compressed narration is preferable:

```text
48 kbps MP3   ≈ 18 MB for 50 minutes
32 kbps Opus  ≈ 12 MB for 50 minutes
```

Azure cost:

```text
42k unique characters   ≈ $0.63 at $15 per 1M characters
71k non-deduplicated    ≈ $1.06
```

This is well inside the existing 500k-character monthly allowance. Storage, not
TTS cost, is the main constraint. Generation time is roughly 1–2 hours for 766
clips.

### Backward compatibility

- No existing lesson file changes are required.
- `narrate` is optional and creates no slide.
- Existing `recall`, `listen`, `explain` and manifest entries keep working.
- Lessons without narration behave exactly as today.
- No Glon runtime or frozen-S1 changes.

### Recommendation

Implement narration as an optional sidecar plan with an optional
`narrate [...]` authoring directive. Reuse `recall` for Cantonese-to-Cantonese
drills: narration supplies the stimulus and cue audio, while the existing
reveal path supplies the hidden model answer and answer audio. This is smaller
and more backward-compatible than adding a new `respond` card type, and it
directly supports all four teaching modes.
