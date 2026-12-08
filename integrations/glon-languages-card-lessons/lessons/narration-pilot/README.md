# Narration pilot — spoken teaching

This directory preserves the GL-CANTONESE-SPOKEN-NARRATION-IMPLEMENTATION-01
pilot. It is preview-only and is not part of the production curriculum.

```text
Chapter        Narration pilot — spoken teaching
Main unit      Upper-Intermediate Cantonese (main-2)
Unit id        unit-narration-pilot
Lesson id      narration-pilot-01
Cards          7
Narration      data/narration-pilot-01.json
```

The lesson demonstrates:

1. Spoken English → spoken Cantonese.
2. Spoken Cantonese → spoken Cantonese.
3. Oral substitution with a Cantonese cue.
4. Oral grammatical transformation.
5. A grammatical explanation alternating English and Cantonese examples.

Each card has a `narrate [...]` block. The block attaches to the preceding card
and creates no additional slide. The application parser strips the directive
before the Glon card engine evaluates the bundle; the sidecar supplies ordered
audio resources.

Voices:

```text
English narrator   en-NZ-MollyNeural
Cantonese speaker  zh-HK-WanLungNeural
```

English narration is compressed MP3 and deduplicated by text hash. Cantonese
examples reuse existing recordings where available; the new model answer
`我飲緊茶。` has a normalised WAV so the existing answer path remains
compatible.

The sidecar includes a `bundleHash`. If the lesson changes, the runtime ignores
the sidecar rather than playing mismatched narration.
