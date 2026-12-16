# GL-LANGUAGES-MANDARIN-01A — Spoken Mandarin narration

Date: 2026-12-16
Branch: `mandarin-01`
Build: `20261216-mandarin-01a`
Scope: update the existing Mandarin experimental preview at
`/var/tmp/glon-fsi-mandarin-01-preview` (no new deployment tree). No English
course, production accounts, runtime, frozen S1, shared preview, vocabulary
preview or live database changes.

## 1. Preview URL

Trusted browser-facing URL (existing preview credential; redirects to
`/student/`):

```text
https://preview.canto.tungjung.nz/experimental/mandarin-01/
```

The operator root route is active (verified 2026-12-16: authenticated
`https://preview.canto.tungjung.nz/experimental/mandarin-01/` follows to
`/student/` with HTTP 200 over the publicly trusted certificate). The isolated
loopback backend remains on internal `https://127.0.0.1:9483`; loopback ports
are not browser-facing URLs.

## 2. What was reused

The existing English/Cantonese spoken-narration architecture was reused
without runtime or card-engine changes:

- optional `narrate [...]` directives attached to the preceding card and
  stripped before the Glon runtime sees the bundle;
- ordered narration sidecar keyed by lesson and slide with `bundleHash`
  validation (`narration/mandarin-01-day-01.json`, bundle hash `db74ac31`);
- existing player narration queue, preload cap (eight segments per card),
  generation tokens, automatic narration on card entry, manual replay,
  answer-concealment, reveal-stop and separate answer-audio paths;
- existing split preferences: instruction-language narration vs target-language
  narration, plus independent target-only replay;
- existing Azure Speech narration pipeline (REST endpoint, workstation key
  file `~/.config/glon-languages/azure-speech.key`, `audio-24khz-48kbitrate-mono-mp3`,
  sha256-prefix clip deduplication, manifest entry shape, usage counter);
- existing Cantonese target recordings (`zh-HK-WanLungNeural`) are reused
  unchanged through manifest lookup and read-only file symlinks.

New Mandarin narration source audio is generated only for `zh:` segments.
Existing `yue:` segments resolve to exactly one existing shared Cantonese
recording; no new Cantonese audio was generated.

### Language and voice separation

| Role | Sidecar/lang | Voice | Rate | Format | Source |
|---|---|---|---|---|---|
| Mandarin instruction, explanations, prompts, feedback | `zh` | `zh-CN-XiaoxiaoNeural` | `-5%` | 24 kHz 48 kbps mono MP3 | new files in `mandarin/audio/narration/` copied into the existing preview root `audio/` |
| Cantonese target words, questions and model sentences | `yue` | `zh-HK-WanLungNeural` | existing `-10%` | existing WAV/MP3 | read-only references to shared preview audio |

The combined preview `audio/manifest.json` now has 92 entries: the original 42
shared target/word resources plus 50 Mandarin narration MP3s. All narration
entries carry `kind: "narration"`, `lesson: "mandarin-01-day-01"`, language and
voice provenance. No `en-*` voice or English narration segment appears in the
lesson sidecar or manifest.

## 3. Narration content and pedagogy

Lesson source:
`integrations/glon-languages-card-lessons/mandarin/lessons/mandarin-01-day-01.glon`
(40 `narrate` directives; 40 cards unchanged; 12 target expressions and 3
substitution variants unchanged).

- **40/40 cards narrated:** 85 ordered segments total = **58 Mandarin
  segments** (50 unique MP3 clips after deduplication) + **27 Cantonese target
  segments** (15 unique existing recordings).
- **Explain cards (1, 14, 27, 35):** Mandarin spoken overview/explanation;
  card 14 plays the five existing Cantonese vocabulary recordings as separate
  `yue:` segments; cards 27 and 35 play the existing substituted target
  sentence as `yue:` after the Mandarin explanation.
- **Introduce cards (12):** Mandarin framing and usage/tone explanation with
  the existing Cantonese target audio as a separate `yue:` segment. The
  Mandarin narrator never reads the Cantonese target expression.
- **Listen cards (8):** Mandarin instruction plus Cantonese listening stimulus
  (`yue:`); the written target/meaning stays hidden until **显示文字**.
- **Recall cards (12):** Mandarin prompt only before reveal; no answer segment
  or answer audio is in the pre-reveal narration plan. After the narration
  finishes, the student has unlimited response time; **显示答案** reveals the
  answer and plays the separate Cantonese answer recording.
- **Build cards (3):** Mandarin assembly instruction and completion/feedback
  guidance; the target sentence and its audio remain hidden until **显示句子**
  and the build-order feedback remains visible.
- **Review card (40):** Mandarin completion/feedback and replay/independent
  listening guidance.

Mandarin scripts avoid Cantonese target strings and Cantonese-specific
orthography. Mandarin equivalents are used in prompts (for example “你是哪里
人” / “你会不会说广东话” / “我会说一点广东话”), while Cantonese target text is
kept Traditional for displayed targets and separate `yue:` audio segments.
Mandarin scripts contain no Latin letters, digits, `en` segments or Cantonese
target expressions.

### Pauses, speed, replay and settings

- **Student response pauses:** narration ends after the prompt and does not
  auto-reveal or auto-advance. Tests waited after narration ended, confirmed
  the recall answer remained hidden and no answer audio played, then revealed
  the separate Cantonese answer; working time is unlimited.
- **Playback speed:** isolated `host.js` uses the existing speed setting
  (`1×`, `0.75×`, `0.5×`) for narration playback as well as target/answer
  audio, and updates live narration when the setting changes. Desktop and
  mobile tests selected `0.75×` and observed `narrationAudio.playbackRate ===
  0.75`; replayed narration honors the selected rate.
- **Independent Cantonese replay:** the narration bar has **↺ 重听全部** and
  **↺ 重听粤语** (target-only) controls; the latter plays only `yue:` target
  segments and requests no Mandarin narration. Existing card audio controls
  and word audio remain independent. Tests asserted target-only replay sets
  the audio source to the existing Cantonese recording and makes no new
  `nar-zh-*` request.
- **Separated preferences:** settings labels are **普通话讲解** and **粤语示范**.
  Disabling **普通话讲解** while advancing to an introduce card resulted in zero
  Mandarin narration requests and only the Cantonese target clip playing.
- Localized narration UI remains Simplified Chinese (`教学旁白`, `重听全部`,
  `重听粤语`; narration aria labels and status messages updated in the isolated
  host copy).

## 4. Offline playback

The isolated preview `sw.js` retains the path-scoped cache for
`/experimental/mandarin-01/` (cache name
`glon-path-experimental_mandarin-01-20261216-mandarin-01a`). It adds a
range-safe audio fetch in the isolated copy so media Range/206 requests cache
the complete versioned audio response; the shared English/vocabulary service
workers are unchanged.

Browser test verified static shell + narration MP3s + Cantonese target clip
cached (32 cached entries; 6 narration clips and the target WAV on the tested
cards), then with the browser context offline:

- **↺ 重听全部** replayed cached Mandarin narration;
- **↺ 重听粤语** replayed the cached Cantonese target clip;
- no failed audio requests or audio error codes occurred offline.

## 5. Validation and audio audit

Validator:
`integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py`
(`MANDARIN_VALIDATION_OK`), plus `build_mandarin_preview.py` fail-fast checks
recorded in `integrations/glon-languages-card-lessons/mandarin/validation-report.json`:

- 40 cards, 12 targets, 42 lexicon entries, 42 shared target/word audio
  resources, 0 missing;
- 40/40 cards have narration; 85 segments = 58 `zh` + 27 `yue`; max 8 segments
  per card;
- every `zh` segment has no Latin/digit text, no Cantonese target expression,
  no Cantonese-specific characters, and matching generated MP3 manifest entry
  (`voice: zh-CN-XiaoxiaoNeural`, `lang: zh`, `rate: -5%`, `provider: azure`,
  `textHash` match, file size match);
- every `yue` segment resolves to exactly one existing shared Cantonese
  recording with `zh-HK-WanLungNeural` voice and exact text match;
- zero unintended English narration segments and zero Mandarin pronunciations
  of Cantonese target expressions;
- sidecar bundle hash `db74ac31` matches the lesson bundle; all 65 unique
  narration/target audio URLs returned HTTP 200 in browser API verification.

The browser API validation additionally fetched the served sidecar, manifest
and deploy metadata, verified 58/27 segment counts, 50/15 unique clips, 92
manifest entries, text hashes, voice separation, all 65 audio URLs HTTP 200,
and no English voice anywhere.

## 6. Audio storage and generation cost

Generated with:
`integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py`
(reuses the shared Azure narration endpoint/key/output format/dedupe/manifest
schema; key is never logged).

From `mandarin/narration/generation-report.json` (2026-12-16):

| Metric | Result |
|---|---|
| Provider / voice / locale | Azure Speech / `zh-CN-XiaoxiaoNeural` / `zh-CN`, rate `-5%`, `eastus` |
| Output | `audio-24khz-48kbitrate-mono-mp3` |
| Unique Mandarin clips generated | 50 |
| API requests | 50 |
| Mandarin segment characters | 2,224 |
| Unique-clip characters | 2,102 |
| Generation elapsed / synthesis time | 74.802 s / 74.642 s (including Azure 429 backoff retries) |
| New audio bytes | **2,847,456 bytes (2.72 MiB / 2.85 MB)** |
| Estimated audio duration | ~474.6 s across unique clips |
| Azure usage before → after | 893 → 2,995 characters in 2026-12 (`azure-usage.json`) |
| F0 free-tier limit / remaining | 500,000 / 497,005 characters |
| Incremental Azure cost | **0 USD** inside the F0 free quota; 0 paid API cost; workstation compute/API time reported above |

Updated existing preview root allocation:

- `/var/tmp/glon-fsi-mandarin-01-preview`: **3,392 KiB** (`du -sk`), up from
  **440 KiB** before 01A = **+2,952 KiB (~2.88 MiB)** incremental allocated,
  including the 50 MP3s (2.72 MiB), expanded manifest, sidecar and copied
  generated files. No new deployment tree or duplicate shared assets.
- Repository source audio under `mandarin/audio/narration/` = 2.72 MiB.
- `/` remained 25G used / 40G (65%); `/tmp` 209M / 987M (22%).

## 7. Browser evidence

New focused test:
`integrations/glon-languages-card-lessons/tools/test_mandarin_narration.js`
run against the **public trusted URL** (no fixture, no certificate bypass):

```text
MANDARIN_NARRATION_ACCEPT_OK
```

Evidence: `docs/design/mandarin-01/narration-test-results.json`,
`docs/design/mandarin-01/desktop-narration-card2.png`,
`desktop-recall-pause.png`, `mobile-narration.png`.

Verified:

- API: 40 narrated cards, 58 `zh` + 27 `yue` segments, 50 unique Mandarin clips,
  15 existing Cantonese clips, 65/65 audio URLs HTTP 200, no English voice.
- Desktop 1280×900: card 1 auto-plays Mandarin `nar-zh-7bcf262572`;
  live speed `0.75×`; independent target-only replay plays `fsi-01-01-1.wav`
  with no new `nar-zh` request; listen card keeps answer hidden; recall card
  pre-reveal narration has no Cantonese answer segment and leaves a real
  response pause before reveal; reveal plays separate Cantonese answer audio;
  disabling **普通话讲解** produces zero Mandarin narration requests and only
  Cantonese target audio.
- Mobile 390×844: narration bar visible with no horizontal overflow, narration
  plays, target-only replay works, `0.75×` speed applies, separated settings
  labels present.
- Offline: cache populated for path scope; replay-all and target-only replay
  both play offline with no failed audio requests and no audio errors.
- Full lesson regression `test_mandarin_preview.js` also passed against the
  public trusted URL: `MANDARIN_ACCEPT_OK` (40/40 cards, 50/50 Mandarin clips
  loaded, 3 build cards, word popover, SRS/review, storage isolation, mobile,
  service-worker scope, zero console errors). Evidence updated in
  `docs/design/mandarin-01/browser-test-results.json`.

## 8. Boundaries and open review gates

- No curriculum expansion: still one lesson, 40 cards, 12 target expressions,
  3 substitution variants.
- Native Mandarin-speaker pedagogical review remains required for the Mandarin
  scripts, tone/pronunciation descriptions, Mandarin equivalents and audio
  naturalness. Generated clips are prototype Azure TTS (`approved: false`)
  like the existing preview audio; no human approval is claimed.
- Shared English course, vocabulary preview, production accounts/database,
  Glon runtime and frozen S1 were not changed; the English course keeps its
  existing narration/configuration.
- Shared ordered-card dialect still has no dedicated i18n field; narration is
  authored in `narrate` directives and the sidecar, with isolated UI copies.
  Deep character-explorer/attribution text remains inherited English; existing
  lesson-dialect limitations in `GL-LANGUAGES-MANDARIN-01.md` still apply.

## 9. Reproduce

```sh
cd /home/graham/repos/glon-acct-r
python3 integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py --audit
python3 integrations/glon-languages-card-lessons/tools/validate_mandarin_lesson.py
python3 integrations/glon-languages-card-lessons/tools/build_mandarin_preview.py \
  --preview-root /var/tmp/glon-fsi-mandarin-01-preview \
  --report integrations/glon-languages-card-lessons/mandarin/validation-report.json
env GLON_MANDARIN_BASE=https://preview.canto.tungjung.nz/experimental/mandarin-01 \
  GLON_MANDARIN_EVIDENCE=docs/design/mandarin-01 \
  GLON_MANDARIN_RESULT=docs/design/mandarin-01/browser-test-results.json \
  LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  node integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js
env GLON_MANDARIN_BASE=https://preview.canto.tungjung.nz/experimental/mandarin-01 \
  GLON_MANDARIN_EVIDENCE=docs/design/mandarin-01 \
  GLON_MANDARIN_NARRATION_RESULT=docs/design/mandarin-01/narration-test-results.json \
  LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  node integrations/glon-languages-card-lessons/tools/test_mandarin_narration.js
```
