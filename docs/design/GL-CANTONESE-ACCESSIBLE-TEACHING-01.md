# Accessible teaching for older learners — FSI 25 demonstration

Date: 2026-12-10
Task: GL-CANTONESE-ACCESSIBLE-TEACHING-01
Build: `20261210-accessible-teaching-01`
Preview: https://160.30.240.168:9466/student/
Status: deployed to the educational preview; production, accounts staging,
canonical runtime and frozen S1 unchanged.

## Principle

Make the target language challenging, not the process of learning it. Older
learners should not have to hold an unseen task or source sentence in working
memory while constructing a Cantonese answer.

## What changed

### 1. Authoring guideline

`docs/design/GL-CANTONESE-NARRATION-AUTHORING-GUIDELINE.md` now has an
**Accessible teaching for older learners** section. It requires:

1. the complete task in the learner’s home language;
2. the task kept visible after narration;
3. the same instructions narrated aloud;
4. all source statements shown for translation, substitution and
   transformation;
5. the Cantonese answer and Jyutping hidden until reveal;
6. unlimited thinking time and unrestricted replay;
7. audio-only Cantonese only for listening comprehension or natural
   conversational responses, with optional visual assistance;
8. large, projection-readable typography;
9. no hardcoded English as the home language.

The guideline’s lesson example and QA checklist were updated to match. The
example prompt is now a complete question-and-answer task, not “Listen and
answer in Cantonese.”

### 2. FSI 25 Session 1 — sentence joining and related production cards

The demonstration is `fsi-original-25-day-01`, slides 22–33 and 38–39.

**Before (slide 28):**

```text
Combine the two statements into one contrast.
```

with the two statements hidden behind **Show cue**, and the answer hidden.

**After (slide 28):**

```text
Combine these two statements into one sentence with 雖然…但係…
(although… but…). 1) It is raining today. 2) We still want to go out.
Take your time; replay the narration if you need it.
```

Narration:

```text
Combine these two statements into one sentence with the pattern although
but. First: It is raining today. Second: We still want to go out. Take your
time. → 今日落雨。 → 我哋仲係想出去。 → Now combine them. Take your time.
```

- The full task and both source statements are visible before, during and
  after the narration.
- The combined sentence and Jyutping remain hidden until **Show the answer**.
- The optional cue shows the two Cantonese source statements with Jyutping; it
  does not show the combined answer.
- The task stays visible after reveal.

The other two joining cards (slides 29–30) follow the same pattern.

The substitution cards (26–27) now show the complete task, the full source
sentence and the new word. The response cards (22–25, 38) state what the
learner will hear and what to do, with optional Cantonese cue. The role-play
cards (32–33) state the full task and a frame, not the complete answer; the
slide-32 cue that revealed the answer was removed and its English translation
corrected. The consolidation note now teaches natural subject omission rather
than “keep the subject in each clause”.

### 3. Typography

- Prompt: `clamp(1.5rem, 2.7vw, 2.35rem)` with `line-height:1.45`.
- English gloss: `clamp(1.35rem, 2.3vw, 2rem)`.
- Mobile prompt: `clamp(1.4rem, 5.6vw, 1.9rem)`.

Measured: 22.4 px at 390 px width, 37.6 px at 1440 px width. This is a
presentation-only CSS change; no new text-size setting.

### 4. Existing mechanisms only

No card type, classroom mode or setting was added. The change uses:

- the existing `recall` prompt for the complete visible task;
- the existing `narrate` directive for the spoken task;
- the existing optional `cue` for Cantonese/Jyutping assistance;
- the existing reveal and replay controls.

### 5. Home-language independence

The prompt and instructions are authored content. No engine code was changed
to assume English, and no English-only locale switch was added. A different
home language can supply the same prompt and narration fields; the `en:` and
`yue:` tags describe the two voices, not the learner’s home language.

## Audio

- 17 new English instruction MP3s were generated
  (`en-NZ-MollyNeural`, −5%).
- Existing Cantonese source statements and questions were reused.
- Sidecar: 101 segments, `bundleHash 53509222`.
- English narration contains no Han characters.
- The new clips remain unapproved for student release pending native-speaker
  review, consistent with the existing policy.

## Verification

- Content validator: 50 lessons, 1,681 cards, **0 errors**, 34 existing
  informational character findings.
- Live preview `20261210-accessible-teaching-01`: 50 lessons, served hashes
  match.
- Slide 28, mobile 390×844:
  - prompt visible; answer absent before reveal; cue hidden;
  - **Show the answer** reveals the Cantonese answer and Jyutping;
  - prompt remains visible after reveal;
  - **Replay narration** present; no countdown.
- Slide 28, desktop 1440×900: same behaviour; prompt 37.6 px.
- Slides 22–33 audited: complete prompts on every production card; no cue on
  role-play A/B; answer absent before reveal.
- Layout regression matrix (390×844, 844×390, 390×500, 1024×600, 1440×900):
  goals screen full height, Start visible, content scrolls, Back/Continue
  visible; no page errors.

## Deployment

- Active root:
  `/var/tmp/glon-fsi-preview-current` →
  `/var/tmp/glon-fsi-preview-releases/20261210-accessible-teaching-01`.
- Port 9466 verified; trusted hostname still returns 401 because
  `PREVIEW_TRUST_AUTH` was not supplied. Authentication unchanged.
- Patch record:
  `integrations/glon-languages-card-lessons/patches/gl-accessible-teaching-01.patch`.
- Source lesson and sidecar updated under
  `integrations/glon-languages-card-lessons/lessons/fsi-original-25/` and
  `data/fsi-original-25-day-01.json`.

## Remaining

- Native-speaker approval of the 17 new English instruction clips and the
  reused Cantonese clips.
- A classroom test with older learners and projection.
- The full eight-session FSI 25 conversion is now recorded in
  `GL-CANTONESE-FSI25-COMPLETE-01.md`; the accessible pattern is used in every
  session.
- Physical Android/iPhone smoke test remains recommended; automated checks
  used headless Chromium with viewport and device emulation.
