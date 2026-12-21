# Glon Languages narrated demonstration videos

Reusable, offline workflow for short (2–3 minute) narrated demonstrations of a
Glon Languages lesson. It covers headless capture of the real application,
English narration from a local text-to-speech model, original target-language
recordings placed without overlap, English subtitles, speech-recognition
validation and verified MP4 assembly.

First production: the Taishanese DLI demonstration of 2026-12-21. The scripts
here are exactly the versions that produced and verified that video, so the
timeline and capture steps are written for that lesson; §5 lists what to
change for another course. The workflow record, measurements and decisions are
in OpenViking: `viking://resources/glon-languages/gl-demo-video-workflow-01.md`.

| File | Step |
|---|---|
| `capture.py` | Headless capture: stills, tap points, and the exact recordings the app plays |
| `tts.py` | Offline Kokoro narration with phoneme-level pronunciation fixes |
| `asr.py` | Whisper transcript of each narration line |
| `compose.py` | Timeline: stills, tap rings, narration and clips (no overlap), audio mix, SRT/VTT |
| `subchk.py` | Whisper check of the final mix against every subtitle block |
| `encode.sh` | Two MP4s (soft subtitles and burned-in), full decode, silence map |
| `onset_check.py` | Planned vs measured onset of every narration line and clip |
| `narration-script.example.json` | The Taishanese narration script (format example) |

## 1. Dependencies and installation

These must be on the PATH: Python 3.10+, `ffmpeg` and `ffprobe` (built with
libass for burned subtitles), and the fonts DejaVu Sans and Droid Sans Fallback
(the fallback is used for CJK captions).

Create a working directory outside the repository. Models, captures and
outputs must never be committed.

```sh
W=$(mktemp -d ~/.cache/agent-tmp/demo.XXXX)
python3 -m venv "$W/venv"
"$W/venv/bin/pip" install kokoro-onnx soundfile faster-whisper pillow
mkdir -p "$W/models" "$W/cap" "$W/narr"
cd "$W/models"
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  curl -sSL -o "$f" "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f"
done
sha256sum kokoro-v1.0.onnx voices-v1.0.bin
# 7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5  kokoro-v1.0.onnx
# bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d  voices-v1.0.bin
```

On first use, Whisper `small.en` (int8) downloads itself into `$W/models`.

Capture uses Playwright with Chromium (`pip install --user playwright` and
`playwright install chromium`). Run `capture.py` with the user Python that has
Playwright. All other scripts run with `$W/venv/bin/python`.

The whole environment takes about 1.3 GB: the venv is 466 MB and the models
about 800 MB.

Measured peak memory:

| Step | Peak memory |
|---|---|
| Kokoro | 0.8 GB |
| Whisper | about 1 GB |
| Each x264 encode | 2.4 GB |

On WSL, run every step sequentially. Never run a browser, an encode and a
model at the same time.

## 2. Offline speech synthesis and recognition

Everything runs locally on the CPU, with no API keys or paid services.

- **Narration.** Write `$W/narr/script.json` as a list of `{id, text}`; an
  optional `sub` field gives explicit subtitle breaks with `|`. Then run:

  ```sh
  "$W/venv/bin/python" tts.py "$W" af_heart 0.95 "$W/narr" "$W/narr/script.json"
  ```

  The voice is `af_heart`, speed 0.95. Spell numbers as they should be spoken
  (`nineteen-sixties`); `compose.py` shows the display form in the subtitles.
- **Pronunciation fixes.**
  1. Inspect a word with `k.tokenizer.phonemize(word, "en-us")`.
  2. Synthesise the candidate phoneme strings.
  3. Keep the variant Whisper transcribes correctly.
  4. Add it to `FIX` in `tts.py`.

  Example: the default `tˌeɪʃənˈiːz` ("tay-shuh-neez") was heard as
  "Taiwanese", so it was replaced with `tˌaɪʃɑːnˈiːz`. Before writing a script,
  check every language name, place name and romanised term this way.
- **Line validation.** Run:

  ```sh
  "$W/venv/bin/python" asr.py small.en "$W/models" "$W"/narr/*.wav
  ```

  Spelling variants (practised/practiced) and spoken homophones (aloud/allowed)
  are acceptable. A wrong language name or product name is not.

## 3. Environment variable configuration

`capture.py` reads these, and only these, from the environment:

| Variable | Meaning |
|---|---|
| `GLON_DEMO_URL` | Student page of the lesson preview (trusted `https://preview.canto.tungjung.nz/...` URL) |
| `GLON_DEMO_USER` | Preview HTTP basic-auth user (omit for an unauthenticated page) |
| `GLON_DEMO_PASS` | Preview HTTP basic-auth password |

Set the credentials in the shell for the run only, for example with
`read -rs GLON_DEMO_PASS; export GLON_DEMO_PASS`. Never write them into these
scripts, Git, OpenViking, reports or logs.

Each capture uses a fresh Playwright context. Learner state lives in the
page's localStorage, so the capture is a new learner, the server is not
modified, and no browser profile or cookie is kept.

## 4. Capture (`capture.py`)

```sh
python3 capture.py "$W/cap"      # user Python with Playwright
```

- **Viewport.** 1280×720 at device scale factor 1.5 gives 1920×1080 stills.
- **Lesson frame.** The lesson runs in `iframe#lesson-frame`. The script
  attaches to it through the element and waits until its URL is
  `preview.html`.
- **Audio hook.** An init script wraps `HTMLMediaElement.prototype.play` and
  records `el.src` and `el.dataset.rid` (the resource id), `playbackRate` and
  `preservesPitch`. Each recording played is saved by content hash, so the
  video uses the exact clip the app played. Use `el.src`, not `currentSrc`:
  `currentSrc` still names the previous clip when `play()` is called.
- **Taps.** Before every click the script takes a still and records the
  button's centre; `compose.py` draws the orange ring there.
- **Events file.** `events.json` lists every still, tap point and played
  recording (with rid, rate and pitch flag).

## 5. Course-specific configuration

For a new course, demonstration or edition, change these and nothing else:

1. **Lesson map.** Walk the lesson first and list the cards, buttons and
   resource ids. Pick one or two examples per mechanism: vocabulary
   introduction, replay, slow, recall, building, listen-first and role-play.
   Never pick cards whose audio is unavailable, and show only features that
   work.
2. **`capture.py` (after `fr.wait_for_selector`).**
   - The entry navigation ("Continue learning", "Start").
   - The `skip()` predicates that find each chosen card by its text.
   - The tile list for the sentence-building example.
   - Which listen card to use.
3. **`script.json`.** Write new narration. It should explain how the system
   teaches, with provenance in one sentence. Then check its pronunciation (§2).
4. **`compose.py`, the `timeline` block.**
   - Still prefixes (the `NNN-` numbers from the capture).
   - Resource ids.
   - Caption text: `[Taishanese] … — "…"`, `[Cantonese] …`, `[Mandarin] …`.
     On listen-first cards use only `[<language> recording]`.
   - Gaps and thinking time.
   - The `log` kind label `"taishanese"` (the name of the original-language
     audio).
5. **Rendering settings to keep.**
   - Gap rules: 0.4–0.8 s after narration, 0.9–1.6 s after a clip, and 2.2–2.6 s
     of thinking time before a reveal.
   - Slow audio: reproduce the player exactly with `atempo=0.75`, which keeps
     the pitch, as the browser does.
   - Levels: −20 dBFS RMS for both narration and clips, gain only.
   - No music.

## 6. Video generation and validation

```sh
cp narration-script.example.json "$W/narr/script.json"   # or your own
"$W/venv/bin/python" tts.py "$W" af_heart 0.95 "$W/narr" "$W/narr/script.json"
"$W/venv/bin/python" asr.py small.en "$W/models" "$W"/narr/*.wav
"$W/venv/bin/python" compose.py "$W"        # prints "audio overlaps []" or fails review
cd "$W/build" && bash /path/to/tools/demo-video/encode.sh NAME "Glon Languages — <course> demonstration (narrated)"
python3 /path/to/tools/demo-video/onset_check.py .
"$W/venv/bin/python" /path/to/tools/demo-video/subchk.py "$W" "$W/build"
```

Before reporting a video as complete, require all of the following:

1. **Decode.** Full decode exit 0 for both files, and video, audio and subtitle
   durations equal to `timeline.json` (`encode.sh` prints these). Do not use
   `-shortest`: it truncated the AAC track by 5 s in the first build.
2. **Onsets.** Every planned segment is found with its onset within ±50 ms.
   Silence separates all segments, which proves no English and target-language
   audio overlap. The first build's worst error was 0.031 s.
3. **Picture sync.** Extract frames at the midpoint of every clip into one
   contact sheet and check each frame shows the card that is speaking. Check one
   tap ring for placement.
4. **Subtitles.** `subchk.py` mean ≥ 0.9, with every block below 0.8
   investigated. Whisper pulls the first word after a pause back into the
   silence, so confirm a "missing" opening word by transcribing a 5 s excerpt.
   Read the SRT in full for awkward breaks (for example after "U.S.").
5. **Layout.** The app frame is 1728×972 above a 108 px caption band, so
   captions (ours or YouTube's) never cover the app's bottom buttons.
6. **Originals.** Write outputs with `cp -n`. Record the sha256 of every output
   and of the preserved original video.

## 7. Model licensing and attribution

Licences checked from installed package metadata on 2026-12-21 unless marked
"upstream". Confirm the upstream terms again before publishing videos
commercially or redistributing models or binaries.

| Component | Used for | Licence |
|---|---|---|
| kokoro-onnx 0.6.1 | TTS runtime | MIT (package LICENSE) |
| Kokoro-82M v1.0 weights and voices (`kokoro-v1.0.onnx`, `voices-v1.0.bin`) | narration voice | Apache-2.0 (upstream model card, hexgrad/Kokoro-82M) |
| phonemizer 3.6.0 | Kokoro text-to-phoneme | **GPL-3.0** (package metadata) |
| espeakng-loader 0.2.4 (bundles libespeak-ng 1.52) | phoneme backend | no licence file in the wheel; espeak-ng is **GPL-3.0-or-later** (upstream) |
| onnxruntime 1.23.2 | model runtime | MIT |
| faster-whisper 1.2.1, CTranslate2 4.9.4 | speech recognition (validation only) | MIT |
| Whisper `small.en` (Systran/faster-whisper-small.en conversion of OpenAI Whisper) | validation only | MIT (upstream) |
| Playwright 1.63 and Chromium | capture | Apache-2.0 (Playwright); Chromium BSD-style (upstream) |
| soundfile, numpy, Pillow, PyAV | audio and image handling | BSD-3-Clause, BSD, MIT-CMU, BSD-3-Clause |
| FFmpeg with libx264 and libass | encoding | the local build is GPL when libx264 is enabled (upstream) |
| DejaVu Sans, Droid Sans Fallback | burned captions | Bitstream Vera-derived free licence; Apache-2.0 (upstream) |

**Requirements.**

- Do not commit or redistribute models, the venv or espeak-ng binaries. These
  scripts install nothing; each user installs the dependencies under their
  terms.
- These scripts are our own code and contain no GPL code. `tts.py` imports
  `kokoro_onnx`, which imports the GPL-3.0 `phonemizer`. That is fine for local
  use, but decide before distributing these scripts bundled together with their
  dependencies.
- Generated narration audio and videos are outputs, not copies of the tools.
  The Kokoro (Apache-2.0) terms do not restrict the output.
- **Attribution.** In the video description, disclose that the English
  narration is a synthetic voice, for example: "English narration: synthetic
  voice generated locally with Kokoro-82M (Apache-2.0)."
- **Recordings.** Credit the source of the original target-language recordings
  as recorded in the lesson provenance (for Taishanese: the U.S. Army Language
  School / DLI course, early 1960s). Follow the course's own release policy for
  recording rights.

## 8. What is never committed

Credentials, browser profiles and cookies, downloaded models, the venv,
captures (`cap/`), narration audio (`narr/*.wav`), builds (`build/`) and
generated videos. See `.gitignore`.
