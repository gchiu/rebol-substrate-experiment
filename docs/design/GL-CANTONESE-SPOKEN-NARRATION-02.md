# GL-CANTONESE-SPOKEN-NARRATION-02 — pilot corrections

Date: 2026-12-08
Preview build: **`20261208-narration-pilot-04`**
Preview: **https://160.30.240.168:9466/student/** (`canto` / `test`)

Application commit: **`408f0f0`**
Content commit: **`966c4b2`**

The narration architecture from `GL-CANTONESE-SPOKEN-NARRATION-01` is
preserved.

---

## 1. Content corrections

| Card | Correction |
|---|---|
| 3 | Prompt is now **“Say: I'm drinking coffee.”**, so the model answer matches the task. |
| 4 | Now an open-ended question exercise: **“Answer the question in Cantonese.”** The revealed translation is explicitly labelled **“Example answer: I'm drinking coffee.”** |
| 5 | Narration now ends **“Now say it with this word.”** It no longer translates the Cantonese cue `茶` into English. The cue remains audio-only. |
| 6 | Prompt is now **“Ask what someone else is drinking.”** |
| 1 | Developer note replaced with a learner instruction: **“Instruction: Listen to the spoken narration, then answer aloud before revealing the model.”** |
| 7 | Developer note replaced with a learner practice instruction: **“Practice: Replay the narration, answer aloud, and reveal the model only when you have finished.”** |
| — | Lesson objective is now learner-facing: listening, answering aloud, substitution and statement-to-question transformation. |
| 2 | `咁做啦` is shown with contextual Jyutping **gam2 zou6 laa1**, and the pilot uses a new Cantonese clip `nar-yue-gam2-zou6-laa1` with an explicit SAPI tone override. This remains subject to the existing linguistic review. |

The goals screen now excludes `Instruction:` and `Practice:` cards from
**Grammar Goals**; only the actual grammar explanation is shown there.

## 2. Player corrections

- Removed the fixed **“Recall from the English cue.”** heading on narrated
  recall cards. The authored prompt is the only instruction shown.
- Answer controls are now distinct from narration:
  - **▶ Play answer / ⏸ Pause answer / ↻ Replay answer**
  - **▶ Slow answer**
  - **↺ Replay narration** remains separate.
- Removed the redundant extra answer replay button. A revealed answer now has
  two controls, not three.
- Mobile navigation and answer buttons now size to their text and no longer
  overflow; verified on iPhone 13.
- Header labels now read **Main Unit 2 · Chapter 5 · Pilot**.
- Goals screen reads:
  - **Main Unit 2 · Upper-Intermediate Cantonese · Chapter 5 · Narration
    pilot — spoken teaching · Pilot**
  - **Chapter 5 · Narration pilot — spoken teaching**
- The goals category no longer shows “Cantonese Foundations” for this
  Upper-Intermediate pilot.

## 3. Narration preloading

`preloadNarration()` prepares up to eight audio elements for the current card
only. Replay reuses those elements. Preload state is cleared on navigation, so
memory and network use remain bounded to the current card.

Segments are played from the preloaded elements; a generation token still
prevents stale callbacks after navigation.

### Inter-segment gap measurement

Measured with the same headless Chromium setup and a test server that adds a
**1-second delay to every audio response**. Gaps were measured between the
`ended` event of one segment and the `playing` event of the next, on Card 2
(English → Cantonese → English).

```text
Before preloading:  1,017 ms and 1,037 ms
After preloading:       2 ms and     3 ms
```

The first segment can still wait for its initial download under the artificial
delay; the correction removes the cumulative gap between subsequent segments.

## 4. Verification

Tested on desktop 1280×800 and iPhone 13 emulation:

- all four oral modes: English cue, Cantonese question, substitution, and
  statement-to-question transformation;
- narrated grammar explanation alternating English and Cantonese;
- answer hidden before reveal and played separately after reveal;
- **↺ Replay narration** repeats the question/instruction without revealing the
  answer;
- autoplay allowed and autoplay-blocked fallback;
- **Narrate cards** disabled and **Mute audio** enabled;
- navigation during narration stops the old clip;
- mobile button text fits;
- sidecar hash mismatch is ignored;
- existing FSI 27 lesson remains 45 cards with no narration bar;
- no page errors or failed audio requests.

The final Caddy test passed on `https://127.0.0.1:9466` with the service worker
enabled and build `20261208-narration-pilot-04`.

## 5. Validation

```text
lessons: 50  cards: 1,658  audio: 454  characters: 403
findings: 34  errors: 0
```

## 6. Boundaries

- No changes to production.
- No changes to `9456` engineering acceptance staging.
- No canonical runtime or frozen S1 changes.
- No narration generated for the rest of the curriculum.
- The pilot remains the only narration-enabled content.
