# GL-CANTONESE-SPOKEN-NARRATION-IMPLEMENTATION-01 — final report

Date: 2026-12-08
Status: implemented and installed on the isolated educational preview only.

Preview build: **`20261208-narration-pilot-02`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

---

## 1. Commits

Application:

```text
ee61300  feat(narration): add optional narrate directive and ordered sidecar playback
5718080  fix(narration): stop narration when returning to goals
2cebf01  docs(narration): record final pilot preview build
```

Pilot content:

```text
9ce7ec2  content(narration): add spoken teaching pilot
```

Related design/report files:

```text
docs/design/GL-CANTONESE-RECALL-UX-01.md
docs/design/GL-CANTONESE-RECALL-NARRATION-DESIGN-SUMMARY.md
docs/design/GL-CANTONESE-SPOKEN-NARRATION-IMPLEMENTATION-01.md
```

Application patch:

```text
integrations/glon-languages-card-lessons/patches/gl-spoken-narration-01.patch
```

## 2. Implemented behaviour

- Optional `narrate [...]` directive attached to the preceding card.
- `narrate` creates no slide; all seven existing card types are unchanged.
- Ordered English and Cantonese narration segments.
- Automatic narration on card entry, independent of target-audio autoplay.
- Respects **Narrate cards** and **Mute audio** preferences.
- Browser-autoplay fallback: **▶ Play narration**.
- **↺ Replay narration** restarts the teaching sequence.
- Replay does not reveal the answer.
- Answer reveal stops narration and plays the model answer separately.
- Navigation stops audio immediately and clears the queue.
- Generation tokens prevent stale callbacks and overlapping playback.
- Sidecar `bundleHash` validation prevents mismatched narration after content
  edits.
- English narration is compressed MP3 and deduplicated by text hash.
- Existing Cantonese recordings are reused where available.

Voices:

```text
English narrator   en-NZ-MollyNeural   (New Zealand English)
Cantonese speaker  zh-HK-WanLungNeural
```

## 3. Pilot

New preview-only chapter:

```text
Unit       Narration pilot — spoken teaching
Unit id    unit-narration-pilot
Lesson     narration-pilot-01
Cards      7
```

Demonstrations:

1. Spoken English → spoken Cantonese.
2. Spoken Cantonese → spoken Cantonese.
3. Oral substitution with a Cantonese cue.
4. Oral grammatical transformation.
5. Narrated grammar explanation alternating English and Cantonese examples.

Pilot sidecar: `data/narration-pilot-01.json`
Bundle hash: `a0f30259`
Pilot audio: 9 English MP3s + 1 Cantonese WAV, **315,768 bytes**.

## 4. Browser verification

Verified with actual media playback instrumentation:

```text
Desktop 1280×800 and iPhone 13
Autoplay enabled and disabled
English → Cantonese → English ordering
Replay restarts at segment 1
No answer audio before reveal
Reveal plays the separate model answer
Mute produces zero play calls and a visible status message
Navigation during narration stops the old clip
Sidecar hash mismatch ignored
Existing FSI 27 lesson: 45 cards, no narration bar
No page errors or failed audio requests
```

The same checks passed through Caddy on `https://127.0.0.1:9466` with the
service worker enabled.

## 5. Validation

```text
lessons: 50  cards: 1,658  audio: 454  characters: 403
findings: 34  errors: 0
```

The validator treats `narrate` as presentation metadata, not a card.

## 6. Boundaries

- No changes to `9456` acceptance staging or its database.
- No production deployment.
- No canonical Glon runtime or frozen S1 changes.
- Existing lesson files remain valid.
- Narration was generated only for the pilot; the full curriculum was not
  regenerated.
