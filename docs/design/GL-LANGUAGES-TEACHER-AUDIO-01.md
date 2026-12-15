# GL-LANGUAGES-TEACHER-AUDIO-01 — browser recording for missing vocabulary audio

> **Deployment URL update (2026-12-14):** browser-facing development/evaluation URLs follow standing policy §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — only trusted HTTPS on `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`; raw IPs and non-standard ports are internal loopback backends, not teacher/student URLs. `learn.tungjung.nz` is production-only.

Date: 2026-12-14
Branch: `vocabulary-01`
Preview build: `20261214-preview-path-01`
Scope: isolated vocabulary preview only. Shared preview (9466), live pilot-10
classroom/SQLite (9470/9476), runtime and canonical curriculum were not changed.

## 1. Facility

Teacher-reviewed recording page (teacher authentication required):

```text
https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html
```

It is linked from the vocabulary evaluation landing page and pronunciation
review page under the same `/experimental/vocabulary-01/` path. The existing
pronunciation-review page continues to use the preview student credential
(`canto`/`test`); the recording page and recording endpoints require the
teacher credential, rotated out of band and stored only in the mode-0600 file
`/home/graham/glon-languages/private/.preview-teacher-password` outside Git
(the temporary `teacher:test` credential is retired).

### Initial queue

The queue is generated automatically from the isolated preview lexicon,
manifest and the FSI 25 Session 1 vocabulary selection
(`pronunciation-review/selection.json`):

- scope vocabulary entries: 22 (14 audio-backed taught words + 8 gloss-only)
- **initial missing-audio queue: 8 entries** (in selection order):
  勤力 (kan4 lik6, hard-working), 讀書 (duk6 syu1, to study; to read),
  畢唔到業 (bat1 m4 dou2 jip6, cannot graduate), 結咗婚 (git3 zo2 fan1,
  got married), 好多 (hou2 do1, many; a lot), 怕 (paa3, afraid),
  每晚 (mui5 maan5, every evening), 三年 (saam1 nin4, three years).
- across the whole preview lexicon, 139 non-sentence vocabulary entries are
  currently missing published audio (shown as `All lexicon missing` in the
  stats); the 8-entry FSI 25 scope is the initial test queue.

Queue state is computed on every request:
`missing` = scoped vocabulary with no published manifest/lexicon audio and no
active draft; `drafts` = active drafts awaiting approval; `approved` = approved
recordings in scope. Saving a draft removes it from `missing`, approving it
moves it from `drafts` to `approved`, and discarding a draft returns it to
`missing`.

### Browser controls and UI

The page displays Traditional Chinese, editable Jyutping pronunciation and
English meaning, and the stable lexical identifier for the current queue item.
Controls:

- **● Record** — requests microphone permission (`getUserMedia`) and starts
  capture;
- **■ Stop** — stops capture and converts to a normalized WAV preview;
- **▶ Listen** — plays the recorded take;
- **↻ Re-record** — discards the take and starts a new recording;
- **Save & Next** — uploads the take as a draft and automatically advances to
  the next missing queue entry;
- draft cards provide **Listen draft**, **Approve & publish**, **Re-record** and
  **Discard draft**; approved cards provide **Listen published**.

Before saving, the teacher can edit the Jyutping field to correct the
pronunciation. The server validates one syllable per Han character and tone
1–6; the corrected reading is stored with the draft, applied to the lexicon
word/characters on approval, and recorded with `originalJyutping` and
`recordedJyutping` provenance.

## 2. Reused existing authoring recording functionality

Investigated `/home/graham/glon-languages/web/author/author.js`,
`/home/graham/glon-languages/web/author/index.html` and
`/home/graham/glon-languages/tools/authoring/`:

- existing authoring phrases use `setupAudio()` with
  `navigator.mediaDevices.getUserMedia({audio:true})` + `MediaRecorder`
  (`ondataavailable` chunks → Blob → data URL in local `_media`), and
  `markTeacherAudio()` sets `audioSource:"teacher"`, `audioApproved:false`,
  `audioStatus:"pending"`, `audioApprovedAt/By`, and `audioProvenance`;
- `setupSyntheticAudio()` implements teacher approval/rejection of audio and
  teacher recordings are never overwritten by regeneration;
- the authoring server (`tools/authoring/server.py`) is bound to loopback and
  exposed through Caddy under a teacher-only path with an internal header
  (`X-Glon-Authoring: 1`), while its `audio.py` generates Azure TTS only.

For this facility we reused:

1. the `getUserMedia` microphone permission/recording controls and Blob/audio
   preview flow;
2. the authoring teacher-approval vocabulary (`audioSource`, `audioApproved`,
   `audioStatus`, `audioApprovedAt`, `audioApprovedBy`, `audioProvenance`);
3. the teacher-only loopback-worker + Caddy basic-auth/header protection
   pattern, adapted to `teacher` auth and `X-Glon-Recording-Auth: teacher`.

Added beyond the authoring prototype: raw Web Audio PCM capture with
`MediaRecorder` + `decodeAudioData` fallback, WAV normalisation, server upload,
stable lexId association, draft/approval persistence into the preview
manifest/lexicon, and automatic queue updates. Existing authoring files were
not modified.

## 3. Storage, normalisation, provenance and publication

### Capture and normalisation

The browser prefers direct Web Audio PCM capture
(`AudioContext` + `MediaStreamSource` + `ScriptProcessorNode`) which yields
platform-independent float PCM on desktop, Android and iPhone browsers; if
that is unavailable, if the audio context is suspended by the browser, or if
raw capture fails, it falls back to `MediaRecorder` with `audio/mp4`,
`audio/webm;codecs=opus` or another supported MIME and decodes with
`decodeAudioData`. The client resamples to 24 kHz mono and encodes 16-bit PCM
WAV; the server validates the WAV, resamples/downmixes if needed, rejects
silence/short/long recordings, applies the same loudness policy as the
existing speech tooling (RMS −16 dBFS, peak −1 dBFS, 5 ms/10 ms fades), and
writes **24 kHz mono 16-bit PCM WAV**, matching the student audio player’s
existing word recordings.

### Stable lexical identifier

Every missing-audio item is a lexicon word with a stable `lexId` (for example
`w:畢唔到業`). A recording resource id is derived deterministically from it:
`word-teacher-<sha1(lexId)[:12]>`. Draft and manifest records both carry the
exact `lexId`; approval writes `word.audio = resourceId` and the manifest entry
contains `kind:"word"`, `lexId`, `text`, `jyutping`, `gloss`, `characters`.

### Draft vs approved state

- **Save draft:** normalized WAV written to
  `pronunciation-review/drafts/<resourceId>.wav`; metadata and provenance in
  `pronunciation-review/recordings.json`; nothing is written to
  `audio/manifest.json` or `lexicon.json`. Status is `draft`, `draft:true`,
  `approved:false`.
- **Approve & publish:** copies the WAV to `audio/<resourceId>.wav`, adds an
  approved `source:"teacher"` manifest entry (`approved:true`, approval
  timestamp/by, lexId, jyutping, characters, duration/sha256/provenance),
  updates the lexicon word with `audio`, `audioApproved`, `audioApprovedAt/By`,
  `audioStatus:"approved"`, `audioProvenance` (and corrected Jyutping +
  per-character readings if edited), and updates the registry entry to
  `status:"approved"`. This is preview publication only; the live classroom is
  untouched.
- **Discard draft:** removes the draft file, records discarded provenance in
  history, and returns the entry to the missing queue.
- **Re-record:** discards the draft and reselects the entry for a new take, or
  replaces an unsaved take on the recording form; revisions/history are kept in
  the registry.

### Subsequent lesson generation

`build_vocabulary_preview.py` now loads approved teacher recordings from
`pronunciation-review/recordings.json`, reapplies their lexicon audio links,
corrected readings and provenance, propagates a corrected word pronunciation
to sentence lexicon entries containing that word, and still runs the mandatory
`validate_jyutping.py` structural gate. Propagation is deliberately safe: it
updates only occurrences whose sentence reading still matched the word’s
original reading; occurrences with an existing contextual reading difference
are preserved and recorded under `contextualPronunciationPreserved` so
legitimate Cantonese tone changes are never auto-overwritten. The integration
test confirms an approved corrected recording survives a subsequent builder
run, passes validation, updates matching sentence entries, and preserves a
contextual tone change.

## 4. Authentication and HTTPS/browser support

Caddy on the isolated preview uses path-specific authentication:

- `/pronunciation-review/api/recording/*` and
  `/pronunciation-review/record*`: **teacher only** (rotated preview teacher
  credential stored in the mode-0600 file outside Git; temporary `teacher:test`
  retired); Caddy injects `X-Glon-Recording-Auth: teacher` and strips
  any client-supplied copy. The server also rejects missing/wrong header with
  HTTP 403, so direct loopback access without the teacher proxy header fails.
- existing preview/review/decision endpoints and static pages: existing
  `canto`/`test` or teacher credentials; shared preview/pilot untouched.
- Verified: recording page/state no auth → 401, `canto` → 401, teacher → 200;
  direct API without header → 403.

HTTPS/device notes:

- the page requires a secure context (`window.isSecureContext` check, friendly
  error, and `getUserMedia` feature check);
- capture uses Web Audio/MediaRecorder APIs present on current desktop Chrome,
  Android Chrome and iPhone Safari; the fallback path covers browsers without
  `createScriptProcessor`/raw capture;
- under the standing deployment policy (§1.1 of
  `docs/GLON-LANGUAGES-RELEASE-POLICY.md`), the teacher URL is the trusted
  domain path above on standard HTTPS 443. Raw IP addresses and non-standard
  ports are never teacher/student URLs. The loopback preview backend
  (`127.0.0.1:9481`) and recording API (`127.0.0.1:9482`) are internal only;
  the operator-owned root Caddy on `preview.canto.tungjung.nz` routes
  `/experimental/vocabulary-01/` with teacher auth and the internal
  `X-Glon-Recording-Auth` header using
  `vocabulary/evaluation/preview.canto.tungjung.nz.caddy`;
- the path and API changes were verified on a loopback path-prefix fixture
  (Chromium desktop + Android-like mobile emulation, fake microphone, plus
  same-origin shared-preview storage/SW isolation). Applying/reloading the
  root Caddy route is the operator-owned live step; physical iPhone Safari
  acceptance follows on the trusted hostname path once the route is live.

## 5. Verification

- `test_teacher_audio.py` → `TEACHER_AUDIO_API_OK`:
  - initial state: 8 missing FSI 25 entries with Traditional/Jyutping/English;
  - auth header required (403 without);
  - 44.1 kHz stereo upload normalized to 24 kHz mono PCM16 (RMS −16 dBFS),
    draft stored separately, missing queue 8→7, not in manifest/lexicon;
  - corrected Jyutping (`duk6 syu2`) saved in draft and applied on approval;
  - approval writes manifest + lexicon + provenance and moves to approved;
  - discard restores missing queue; invalid syllable/silent audio/approve
    without draft rejected;
  - subsequent builder run preserves approved recording/pronunciation and
    mandatory validator passes.
- `test_teacher_audio_ui.js` (self-contained temp preview copy + Caddy HTTPS
  `/experimental/vocabulary-01/` path fixture; Chromium desktop + Android-like
  mobile emulation, fake microphone) → `TEACHER_AUDIO_UI_OK`:
  - exact eight-entry queue, control buttons, Record/Stop/Listen/Re-record,
    editable Jyutping before save, Save & Next advances to 讀書, correction
    badge/provenance in draft, draft Listen, Approve & publish, approved card,
    draft Re-record returns entry to queue with form refreshed, second draft
    discard returns queue, mobile no horizontal overflow and microphone capture
    ready;
  - same-origin path isolation: shared `/student/` still serves shared preview,
    shared preview storage value preserved, experimental storage key namespaced
    (`glon-scope:experimental_vocabulary-01:`), service-worker scope limited to
    `/experimental/vocabulary-01/`.
- Existing pronunciation-review API/UI tests were re-run after integration:
  `PRONUNCIATION_REVIEW_API_OK` (209/281/64, decisions, builder) and
  `PRONUNCIATION_REVIEW_UI_OK` (64 groups, highlights, audio, links).
- Live isolated backend checks (loopback-only after path policy update):
  - teacher recording page/state: 200 with the rotated teacher credential, 401
    with retired `teacher:test` / `canto:test` / no auth; direct API
    127.0.0.1:9482 without header 403;
  - recording state: scope 22, missing 8, drafts 0, approved 0, 139 missing
    outside scope; clean preview has no `recordings.json` and no drafts;
  - path-prefix loopback fixture verified evaluation, student, pronunciation
    review and teacher recording pages under `/experimental/vocabulary-01/`;
  - shared preview, pilot-10 and runtime files untouched; live root-edge route
    application/reload remains operator-owned per §1.1.

### Commands

```sh
PYTHONPATH=integrations/glon-languages-card-lessons/tools   python3 integrations/glon-languages-card-lessons/tools/test_teacher_audio.py

LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
  node integrations/glon-languages-card-lessons/tools/test_teacher_audio_ui.js
```

## 6. Files

- `integrations/glon-languages-card-lessons/vocabulary/pronunciation-review/record.html`
- `.../pronunciation-review/server.py`
- `.../pronunciation-review/index.html` (link added)
- `.../pronunciation-review/selection.json`
- `.../evaluation/index.html` (facility card + link)
- `.../evaluation/Caddyfile` (internal loopback backend)
- `.../evaluation/preview.canto.tungjung.nz.caddy` (additive trusted preview path routes)
- `.../tools/test_teacher_audio.py`, `.../tools/test_teacher_audio_ui.js`
- `integrations/glon-languages-card-lessons/tools/build_vocabulary_preview.py`
  (approved teacher recording replay + pronunciation propagation; mandatory
  validator remains enforced)
