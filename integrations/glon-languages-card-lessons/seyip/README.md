# Seyip (Taishanese) course — development

The Seyip course for Glon Languages, preserved from the private Taishanese
evaluation sample (build `20261220-taishanese-dli-08`, which existed only on the
development VPS) and extended under **GL-LANG-SEYIP-02**.

**Deployed (GL-LANG-SEYIP-03, 2026-12-23)** to the password-protected preview
`/experimental/vocabulary-01/taishanese-01/student/`, with the Seyip recorder at
`/experimental/vocabulary-01/seyip-recorder/`. See `docs/design/GL-LANG-SEYIP-03.md`.

**Status: development preview. Every Seyip word, character and pronunciation
is pending native-speaker review** (Qinn Wing). The romanisation is the 1962
DLI course's own, shown in the player's `jyutping` field; it is not Jyutping.

## Lessons

| Lesson | Bundle | Cards | Source |
|---|---|---:|---|
| 1 Greetings and classroom exchange | `taishanese-dli-01` | 56 | DLI Lessons 4–6 (unchanged apart from narration and a one-line opening card) |
| 2 What is this? | `taishanese-dli-02` | 52 | DLI Lessons 4–5 |
| 3 School and classroom | `taishanese-dli-03` | 55 | DLI Lesson 6 |

All three follow the accepted vocabulary-first pattern: introduce/recall pairs
for each word, `build` cards for whole sentences, `listen`, a grammar point,
spoken recall, and a closing role-play. Lessons 2 and 3 have no audio yet: their
cards say "Audio unavailable" until the native recordings arrive. Their role-plays
reuse Lesson 1 expressions that do have DLI audio (早晨, 唔該, 你好嗎？, 我好好。, 唔使唔該).

Each lesson has five short English narration points (opening, words, sentences,
grammar, role-play), in the player's existing `narrate` mechanism. The narration
is spoken English only: Seyip is never synthesised.

## Layout

| Path | What |
|---|---|
| `web/` | the servable preview, without the private assets: player, `bundles/`, `lexicon.json` (77 entries), `student/curriculum.json`, `narration/` sidecars, `prompt-roles/`, evaluation page |
| `narration-audio/` | 11 English narration MP3s (offline Kokoro, voice af_heart, 0.95×) and their manifest with hashes |
| `recording-list.md`, `.csv` | the 75 recordings needed from the native speaker, with questions for the speaker |
| `recorder/` | the private Seyip recorder (GL-LANG-SEYIP-03): page, service, queue of 74 items, instructions for the speaker; see `recorder/README.md` |
| `tools/make_recording_queue.py` | builds `recorder/queue.json` from the recording list and lexicon (merges identical items, flags items to check) |
| `tools/import_seyip_recordings.py` | copies approved recordings, with provenance, into a new private asset directory |
| `tools/test_seyip_recorder.py` | recorder API, browser workflow and lesson-card playback checks |
| `tools/build_seyip_preview.py` | assembles a servable preview from `web/`, the narration audio and, optionally, the private archive; writes and checks the narration sidecars |
| `tools/make_seyip_narration.py` | synthesises the narration segments found in the bundles (offline) |
| `tools/make_recording_list.py` | regenerates the recording list from the bundles and lexicon |
| `tools/test_seyip_preview.py` | walks every card of every lesson in headless Chromium |
| `tools/extract_audio.py`, `tools/build_audio_assets.py` | the original DLI clip extraction and inline-manifest scripts (need the private source) |
| `README-dli-sample.md` | the original evaluation sample README, kept as the provenance record |

## What is not in Git, and where it is

The DLI recordings and course scan are rights-unconfirmed and are kept out of
public Git, in a private archive with `SHA256SUMS`:

- `glon-development:~/glon-artefacts/seyip-private-20261223/` (214 MB)
- `ProBook:~/glon-artefacts/seyip-private-20261223/` (the same, verified)

It holds the 18 DLI clips with `clips.json`, the inline audio manifest and
`audio-data.js` as served, the silent walkthrough video, the scanned course
`ED022176.pdf`, the 10 DLI lesson MP3s, page images, and the OFL Cantonese font
(kept out only for size). Its `README.md` lists each item.

## Build and test

```sh
# 1. narration audio (only when a narrate line changes; needs kokoro-onnx, soundfile, ffmpeg)
~/.cache/glon-demo-video/venv/bin/python tools/make_seyip_narration.py --models ~/.cache/glon-demo-video/models
# 2. preview; add --private <archive> for the DLI clips; --write-sidecars after editing a bundle
python3 tools/build_seyip_preview.py --out /path/new-dir/experimental/vocabulary-01/taishanese-01 \
    --private ~/glon-artefacts/seyip-private-20261223 --write-sidecars
# 3. serve /path/new-dir over HTTP and walk every card (one browser, sequential)
python3 tools/test_seyip_preview.py http://127.0.0.1:PORT /path/new-dir/experimental/vocabulary-01/taishanese-01 --private-audio
# 4. recording list, then the recorder queue
python3 tools/make_recording_list.py
python3 tools/make_recording_queue.py
# 5. with approved native recordings (see recorder/README.md):
python3 tools/import_seyip_recordings.py --data DATA --queue recorder/queue.json --out NEW_DIR --operator NAME
python3 tools/build_seyip_preview.py --out ... --private ... --recordings NEW_DIR
```

`test_seyip_preview.py` also takes `--mobile` (phone-size walk with a sideways-
scroll check), and reads `GLON_PREVIEW_USER` and `GLON_PREVIEW_PASSWORD_FILE` for
a password-protected preview.

A narration sidecar is tied to its bundle by the player's bundle hash (FNV-1a
over UTF-16 code units): editing a bundle without `--write-sidecars` makes the
build stop with "stale sidecar".

## Limits to keep in mind

- A lesson's card block must stay under about 511 values for the Glon parser
  (a string counts as 2). Lessons 1–3 measure 467, 437 and 463.
- The course still uses `targetLanguage: "yue"` and the `jyutping` field, so the
  existing player needs no change. See `docs/design/GL-LANG-SEYIP-02.md`.
