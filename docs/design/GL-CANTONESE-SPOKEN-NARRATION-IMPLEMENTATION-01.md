# GL-CANTONESE-SPOKEN-NARRATION-IMPLEMENTATION-01

Date: 2026-12-08
Scope: application and pilot content only. No canonical Glon runtime, frozen S1,
production or accounts-staging change.

Preview build: **`20261208-narration-pilot-02`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)
Application patch: **`patches/gl-spoken-narration-01.patch`**

---

## 1. Implemented design

A new optional `narrate [...]` directive attaches to the preceding card and
creates no slide:

```glon
recall "Answer aloud in Cantonese." "我飲緊咖啡。" "I'm drinking coffee." "我飲緊咖啡。"
narrate [ "yue:你飲緊咩呀？" "en:Answer aloud in Cantonese." ]
```

At build time, `narrate` becomes a sidecar plan keyed by lesson and slide:

```json
{
  "bundleHash": "a0f30259",
  "cards": [
    { "slide": 4, "segments": [
      { "lang": "yue", "text": "你飲緊咩呀？", "audio": "你飲緊咩呀？" },
      { "lang": "en",  "text": "Answer aloud in Cantonese.", "audio": "nar-en-..." }
    ] }
  ]
}
```

The parser validates `bundleHash` against the exact lesson bundle before
attaching any audio. If the lesson changes, the sidecar is ignored instead of
playing mismatched narration.

The application parser removes `narrate` lines before handing the bundle to the
Glon card engine, so the seven existing card types and card counts are
unchanged.

## 2. Playback behaviour

- On card entry, narration attempts to play automatically.
- It is independent of the target-audio autoplay setting.
- It respects **Mute audio** and the new **Narrate cards** preference.
- If the browser blocks autoplay, a **▶ Play narration** control remains.
- After starting, the control becomes **↺ Replay narration** and restarts the
  whole teaching sequence.
- Narration is an ordered queue of English and Cantonese segments.
- A generation token prevents an old `ended` callback from advancing a new
  card.
- Navigating to another card stops narration immediately and clears the queue.
- Reveal stops narration and plays the model answer through the existing
  separate answer-audio path.
- Hidden answers are never included in the pre-reveal narration plan.
- Target/answer audio and narration cannot overlap.

## 3. Voices and audio format

```text
English narrator   en-NZ-MollyNeural   New Zealand English
Cantonese speaker  zh-HK-WanLungNeural Cantonese
```

English narration is generated as **24 kHz 48 kbps mono MP3**. Existing
Cantonese target WAVs are reused where they already exist. New Cantonese model
answers use normalised WAV so the validator and existing answer path remain
compatible.

Identical English narration strings are deduplicated by a stable text hash.
The pilot generated nine unique English clips and one new Cantonese answer
clip; Cantonese examples reuse existing recordings.

## 4. Pilot content

New preview-only chapter:

```text
Main unit       Upper-Intermediate Cantonese (main-2)
Chapter         Narration pilot — spoken teaching
Lesson          narration-pilot-01
Cards           7 (previous card count unchanged by narrate)
```

The pilot demonstrates:

1. Spoken English → spoken Cantonese (`What are you drinking?`).
2. Spoken Cantonese → spoken Cantonese (`你飲緊咩呀？`).
3. Oral substitution (`我飲緊咖啡。` + cue `茶` → `我飲緊茶。`).
4. Oral grammatical transformation (`我飲緊咖啡。` → `你飲緊咩呀？`).
5. A narrated grammatical explanation alternating English and Cantonese
   examples (`咁做啦。`).

The answer for each recall card remains hidden until reveal.

## 5. Browser verification

Tested with actual media playback instrumentation:

```text
Desktop (1280×800) and iPhone 13 viewport
Autoplay enabled and disabled
Mute enabled
Replay
Navigation interruption
Answer concealment and separate reveal audio
Sidecar hash mismatch
Existing lesson without narration
```

Observed:

- Ordered segments play in sequence; slide 2 played English → Cantonese →
  English.
- Slide 1 replay restarted from segment 1.
- Slide 3 had zero `.answer` elements and no answer audio before reveal; reveal
  played `fsi26-017.wav` separately.
- Mode 3 reveal played the new `nar-yue-wo-drink-tea.wav`.
- Navigating during narration stopped the old clip; the new card started its
  own narration.
- Mute produced zero play calls and the status “Audio is muted — enable sound
  in Settings to listen”.
- Disabling **Narrate cards** prevented autoplay; the Play button still worked.
- A sidecar with a wrong `bundleHash` was ignored and the lesson rendered
  without narration.
- An existing FSI 27 lesson opened with 45 cards and no narration bar.
- No page errors or failed audio requests.

The same test passed through Caddy on `https://127.0.0.1:9466` with the service
worker enabled and build `20261208-narration-pilot-02`.

## 6. Content validation

```text
lessons: 50  cards: 1,658  audio: 454  characters: 403
findings: 34  errors: 0
```

The validator now skips `narrate` directives as presentation metadata rather
than treating them as cards.

## 7. Commit boundaries

Application commit:

- `patches/gl-spoken-narration-01.patch`
- `tools/validate-content.py` narrate skip

Pilot content commit:

- `lessons/narration-pilot/narration-pilot-01.glon`
- `data/narration-pilot-01.json`
- curriculum entry for `unit-narration-pilot`
- pilot lexicon entries

No production, `9456` acceptance staging, canonical runtime or frozen S1 files
were modified. Narration for the rest of the curriculum was not generated.
