# GL-LANG-SEYIP-02 — Seyip course preservation, Lessons 2–3, narration and recorder study

Status: development work on branch `development/glon-languages-seyip-01`, based on
the deployed Glon Languages baseline `mandarin-release-01` at `bb15edcf`. Not
deployed. No runtime, player, HOST or S1 change.

## 1. Preservation

The Taishanese evaluation sample existed only on the development VPS
(`/var/tmp/glon-fsi-vocab-01-preview/taishanese-01`, build
`20261220-taishanese-dli-08`). It is now in Git under
`integrations/glon-languages-card-lessons/seyip/` (see its `README.md`).

Kept out of public Git because their reuse rights are unconfirmed:

| Item | Size | Reason |
|---|---:|---|
| 18 DLI clips (WAV), the inline audio manifest, `evaluation/audio-data.js` | 6.6 MB | DLI cassette audio, from a third-party upload asking for attribution and no sale |
| silent walkthrough video | 5.2 MB | contains the DLI audio |
| `ED022176.pdf`, 10 DLI lesson MP3s, page images | 202 MB | the source course scan and recordings |
| `VF-Canto-Large_monochrome.ttf` | 0.6 MB | OFL; out of Git for size only, as upstream does |

They are in a private archive with `SHA256SUMS` (88 files), verified in both places:
`glon-development:~/glon-artefacts/seyip-private-20261223/` and
`ProBook:~/glon-artefacts/seyip-private-20261223/`, 214 MB each.
`tools/build_seyip_preview.py --private <archive>` rebuilds the preview exactly
as served; without the archive it builds a working preview whose DLI-backed
cards show "Audio unavailable".

Character data (hanzi-writer-data, Arphic PL; hanzi-writer, MIT; Unihan, Unicode
licence) is committed with its licence files, as on the existing Cantonese line.

## 2. Lessons 2 and 3

| Lesson | Cards | Introduce/recall pairs | Build | Listen | Other recall | Explain |
|---|---:|---:|---:|---:|---:|---:|
| 1 Greetings and classroom exchange | 56 | 16 | 7 | 2 | 9 | 6 |
| 2 What is this? (DLI L4–5) | 52 | 13 | 7 | 2 | 12 | 5 |
| 3 School and classroom (DLI L6) | 55 | 14 | 8 | 2 | 12 | 5 |

Lexicon: 77 entries (26 existing + 27 words + 24 sentences). Every entry, old and
new, carries `review.status = "pending-native-speaker-review"` and a source note.
Transcribed from the DLI pages (p. 17–25 of ED022176); provisional choices:

- 該乃 / 嚀乃 / 乃乃 (this / that / which): the DLI characters add a mouth radical
  to 該 and 乃 (口+該, 口+乃); written here without it.
- 簿 and 枱: the DLI text prints 部 and 抬.
- Lesson 3 answers 4, 6 and 8: the DLI romanisation says *mò* (have not) where
  the printed characters show 有; the lesson follows the romanisation (冇).
- 乜野 *mot-yé*: from the oral material; the vocabulary list gives *mot* only.
- 該乃係畫報。 is singular here; the DLI sentence is plural.

## 3. Narration

Five short English points per lesson (opening, words, sentences, grammar,
role-play), using the player's `narrate` mechanism and sidecars. Eleven distinct
segments (2.0–6.0 s each) were synthesised offline with Kokoro (kokoro-onnx v1.0,
voice af_heart, 0.95×). Whisper small.en heard all eleven word for word (score
1.000 each). The sources moved from the opening cards to the "About this course"
page; each lesson now opens with its aim in one line.

Card blocks stay under the ~511-value parser limit: 467, 437 and 463 (the same
count gives 505 for the working FSI 25 lesson).

The reusable Kokoro environment is `~/.cache/glon-demo-video/venv` (466 MB),
next to the cached models.

## 4. Recording list

`seyip/recording-list.md` and `.csv`: 75 recordings, 43 words and short
expressions and 32 sentences. They cover every Seyip string the three lessons
show or ask for. 19 have an old DLI clip; the list asks for those too, so the
course is in one voice. The narration needs no Seyip recordings. The list
ends with five questions for the speaker (variety, the 該乃 characters, 冇 vs
有, 簿/枱, 乜野).

## 5. Teacher recorder: minimum changes for Seyip (not implemented)

The recorder is `vocabulary/pronunciation-review/server.py` and `record.html`
(last changed at `16b54063`). It is Cantonese-specific in five places:

1. **Romanisation validation.** `SYLLABLE = ^[a-z]+[1-6]$` (line 36) and
   `_validate_recording_jyutping` (lines 595–607) need one Jyutping syllable per
   Han character. DLI romanisation (*kw'oï-naai*, *to-sīn*) fails both rules.
   Change: a per-course `romanisation` profile in the course data
   (`jyutping` = today's rule; `seyip-provisional` = any non-empty text, no
   syllable count) chosen by the server from the lexicon or curriculum.
2. **Root.** `--root` defaults to the Cantonese preview (line 1171) and the
   server reads one `lexicon.json` and `audio/manifest.json` under it. This
   already works for Seyip by passing `--root` at the Seyip preview: run a second
   instance on another port. No code change.
3. **Queue.** With no `selection.json` the queue is every *non-sentence* entry
   missing audio (lines 466–470). Seyip needs sentences too. Change: include
   sentences when the profile asks, or give Seyip a `selection.json` that lists
   them (the `core` group already takes any lexicon id).
4. **Labels.** `record.html` says "Pronunciation (Jyutping)" and "tone 1–6"
   (lines 97–99, 296–297, 499). Change: take the label and help text from the
   profile.
5. **Import.** There is no file import: audio comes only from the browser
   microphone (`audioBase64`, a WAV the page records). For recordings Qinn Wing
   makes at home, the smallest path needs no server change: a small offline
   script that converts each file to 24 kHz mono PCM16 at −16 dBFS (the
   recorder's own target, line 28) and posts it to the existing draft endpoint
   as `audioBase64`, so the teacher reviews and approves it in the existing
   page. A browser "choose file" control on `record.html`, posting the same way,
   is the alternative.

Inline delivery: the Seyip preview serves audio as `data:` URLs (protected
media requests otherwise prompt for credentials). On approval the recorder
writes `audio/<id>.wav` and a URL entry; the Seyip build would need to inline
approved recordings the way `build_audio_assets.py` does the DLI clips.

## 6. Tests

`tools/test_seyip_preview.py` opens all 163 cards one at a time in one headless
Chromium:

- With the private clips: every card counter correct, no page or console errors,
  narration bars exactly on the 15 narrated cards, inline MP3 narration played on
  all 15, and a DLI clip played from Lesson 1. Result: `SEYIP_PREVIEW_OK`.
- Git-only build: the same result.

## 7. Decisions outstanding

1. Qinn Wing's variety, and written consent for the recordings' use and licence.
2. Whether to cut more DLI clips for Lessons 2–3 meanwhile, or wait for the native recordings.
3. The course's language code: it keeps `yue`, so the player needs no change.
   A Seyip code needs a player change.
4. Whether to implement the five recorder changes in §5 (or only the import script).
5. Whether to update the private preview on the VPS to this build.
