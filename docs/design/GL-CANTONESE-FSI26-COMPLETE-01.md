# FSI Lesson 26 — complete narrated conversion

Date: 2026-12-10
Task: GL-CANTONESE-FSI26-COMPLETE-01
Build: `20261210-fsi26-complete-01`
Preview: https://preview.canto.tungjung.nz/student/
Status: content built; validation and deployment recorded below.

## Result

FSI Cantonese Basic Course, Volume 2, Lesson 26 is converted as **eight
narrated sessions / 194 cards**. The chapter covers the full cook-interview
Basic Conversation, Notes 1–6, Drills 1–15, the listening passage and Say It in
Cantonese.

The selective replay controls from build `20261210-selective-replay-03` are
preserved: Replay all, Replay Cantonese, and individual target-phrase
playback.

## Sessions

| Session | Lesson id | Source coverage | Main pattern | Cards |
|---|---|---|---|---|
| 1 | fsi-original-26-day-01 | BC 1–5, 12; Note 1; Drills 9, 11 | 緊; 唔得閒 | 27 |
| 2 | fsi-original-26-day-02 | BC 6–11, 13–20; Note 2; Drills 7, 10, 15 | 完; 未; 至 | 27 |
| 3 | fsi-original-26-day-03 | Note 3; Drills 1, 2 | gam2/gam3; such/this way | 26 |
| 4 | fsi-original-26-day-04 | Notes 4–6; Drills 3, 6 | 以外; VO-嘅; 冇所謂嘅/是但啦 | 24 |
| 5 | fsi-original-26-day-05 | Drills 4, 5 | 負責; 壞咗添 | 22 |
| 6 | fsi-original-26-day-06 | Drills 8, 12, 13 | measure words; frequency; alone | 21 |
| 7 | fsi-original-26-day-07 | Drill 14; Listening IV; Say It A1–A3, A6 | 傾緊偈; listening | 22 |
| 8 | fsi-original-26-day-08 | Full BC; Say It A/B; role-play | consolidation | 25 |

## Source coverage

- **Basic Conversation:** lines 1–20 across Sessions 1, 2 and the full
  recapitulation in Session 8.
- **Notes:** 1 (Session 1), 2 (2), 3 (3), 4–6 (4).
- **Drills:** 1–2 (3), 3/6 (4), 4–5 (5), 8/12/13 (6), 14 (7), 7/10/15 (2),
  9/11 (1). All fifteen are represented with original FSI items.
- **Listening:** a reconstructed household conversation using 湊仔, 湊仔婆,
  喂, 女仔, 做功課, 自己, with comprehension questions in Session 7.
- **Say It in Cantonese:** selected A/B prompts in Sessions 7–8, including the
  telephone opening and interview role-play.
- **Vocabulary:** introduced in context with Jyutping and a gloss; no separate
  vocabulary-only drill.

## Accessibility

Every production card shows the complete task and all source statements in the
learner's home language, narrates the same instructions, hides the Cantonese
answer and Jyutping until reveal, keeps the task visible after reveal, allows
unlimited thinking and replay, and reserves audio-only Cantonese for listening
and natural responses. Large prompt typography and the selective-replay
controls are retained.

## Linguistic corrections

- 咁 is **gam2** for manner/such/this way; **gam3** only for degree before an
  adjective.
- 身份證 is shown **san1 fan2 zing3**, not the old san1 fan6 zing3.
- VO-嘅 occupations are taught with the natural optional 係 (佢係教書嘅).
- 冇所謂嘅 and 是但啦 are distinguished by use.
- 緊 is kept inside directional compounds.
- Natural short replies and the returned-from 嚟 in 去咗邊度嚟 are taught.
- Dated source items are kept with a source note where they affect usage.

## Audio and duration

- **318 new clips** for this build: 75 Cantonese sentence WAVs and 243
  narration MP3s (English + Cantonese).
- **202 narration references** and **61 target-sentence references** reuse
  existing verified recordings.
- Referenced narration: 2,076.5 s; answer audio: 451.2 s; new audio:
  1,379.7 s.
- Estimated study (narration + answer audio + 12 s per production + 5 s per
  explanation):

| Session | Cards | Production | Estimate |
|---|---:|---:|---:|
| 1 | 27 | 17 | 10.6 min |
| 2 | 27 | 19 | 10.4 min |
| 3 | 26 | 19 | 9.6 min |
| 4 | 24 | 18 | 9.4 min |
| 5 | 22 | 18 | 8.5 min |
| 6 | 21 | 17 | 8.0 min |
| 7 | 22 | 18 | 8.6 min |
| 8 | 25 | 18 | 10.2 min |

At a slower older-learner pace (20 s per spoken response, with replay) the
sessions are approximately **10–14 minutes**.

## Validation and deployment

- Content validator: **54 lessons, 1,580 cards, 541 card-audio resources,
  454 characters, 0 errors**, 37 informational findings (19 missing
  decompositions, 18 absent source stroke geometries).
- Local and live browser checks: FSI 26 shows eight sessions; goals Start is
  visible; Session 2 answer card shows the complete task, hides the answer,
  reveals it with Jyutping and keeps the task visible; Replay Cantonese filters
  to `yue`; Session 3 shows two per-phrase buttons; no page errors.
- Deployment: `20261210-fsi26-complete-01`, 54 lessons. Active root:
  `/var/tmp/glon-fsi-preview-current` →
  `/var/tmp/glon-fsi-preview-releases/20261210-fsi26-complete-01`.
- Trusted hostname serves the same release behind its existing
  authentication; 401 without credentials remains unchanged.

## Native-speaker review

Flag for review:

- all gam2/gam3 manner/degree clips, especially 咁做, 咁講, 咁寫, 咁嘅工,
  咁分;
- 身份證 san1 fan2 zing3, and whether the TTS clip uses fan2;
- -gan in directional compounds (嚟緊, 落緊嚟, 返緊去);
- VO-嘅 occupations and the optional 係;
- 冇所謂嘅 vs 是但啦 in the recorded contexts;
- 邋遢, 辣撻, 皺, 熨, 攞, 山頂, 湊仔婆;
- all newly generated TTS, which remains unapproved.

## Progress and migration

- Identifiers 01–06 are preserved; 07–08 are new.
- Sessions 1–4 keep the interview, 緊/完, 咁 and 以外/occupation themes.
- Sessions 5–8 replace the old broad mixed sessions with focused drills,
  listening and consolidation.
- SRS items remain keyed by expression; re-authored cards may resume at a
  different `lastSlide`. No learner data is deleted.

## Source material not covered

None. The full inventory is in `GL-CANTONESE-FSI26-COVERAGE-01.md`.
