# Vocabulary pre-teaching prototype — FSI 25 Session 1

## Teacher evaluation (GL-LANGUAGES-VOCABULARY-01A/01B/01C, 2026-12-14)

Standing deployment policy (`docs/GLON-LANGUAGES-RELEASE-POLICY.md` §1.1): browser-facing development/evaluation URLs use only trusted `https://preview.canto.tungjung.nz/...`; no raw IP addresses or non-standard ports; `learn.tungjung.nz` is production-only.

Evaluation landing page:
`https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/` (separate authenticated HTTPS preview,
build `20261214-preview-path-01`).

Direct lesson links:
- Normal (61 cards): `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal`
- Fast (53 cards): `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast`

The evaluation page lists the eight missing-audio words and provides direct
lesson buttons. The lesson has a persistent in-lesson Track switch
(Normal/Fast). See `docs/design/GL-LANGUAGES-VOCABULARY-01A.md` for the
evaluation package and sectional-loading investigation,
`docs/design/GL-LANGUAGES-VOCABULARY-01B.md` for the slide 39 correction,
audio update and lesson-wide audit, and
`docs/design/GL-LANGUAGES-VOCABULARY-01C.md` for the constructed-answer
Jyutping/validator work and 畢唔到業 `bat1` correction.
`player-vocab-01e.patch` is the current cumulative player/path patch from the
base preview release; `player-vocab-01a.patch` / `01b` / `01c` / `01d` are
prior versions; `evaluation/` contains the landing page source, the internal
loopback backend Caddyfile and the additive trusted-root path snippet
`preview.canto.tungjung.nz.caddy`.

### Teacher audio recording (GL-LANGUAGES-TEACHER-AUDIO-01)

Teacher recording page (teacher authentication `teacher`/`test` on the isolated
preview): `https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html`.

Automatically lists the 8 FSI 25 Session 1 vocabulary entries missing isolated
audio (勤力, 讀書, 畢唔到業, 結咗婚, 好多, 怕, 每晚, 三年) with Traditional
Chinese, editable Jyutping and English meaning. Controls: Record, Stop, Listen,
Re-record, Save & Next; drafts are stored separately until Approve & publish.
Recordings are normalised server-side to 24 kHz mono 16-bit PCM WAV, associated
with the stable `lexId`, and published to the preview manifest/lexicon with
teacher approval and provenance only after approval. `pronunciation-review/`
now contains `record.html`, the extended `server.py` endpoints (teacher-only
via Caddy basic auth + `X-Glon-Recording-Auth`), `selection.json`, and
`/evaluation/` links to the facility. See
`docs/design/GL-LANGUAGES-TEACHER-AUDIO-01.md` and
`docs/design/GL-LANGUAGES-DEPLOYMENT-DOMAINS-01.md`.

### Teacher pronunciation review (GL-LANGUAGES-PRONUNCIATION-REVIEW-01)

Open `https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/` (linked from the
evaluation page). It reviews the 209 flagged sentence lexicon entries grouped
into 64 repeated discrepancy groups (281 occurrences), with group-level and
per-entry Accept / Correct / Defer decisions, original audio, highlighted
differing syllables/tones, and persisted lexicon provenance. The API service
`pronunciation-review/server.py` is bound to `127.0.0.1:9482` and proxied by
Caddy at `/pronunciation-review/api/*`; decisions are written atomically to
`lexicon.json` and `pronunciation-decisions.json` in the isolated preview copy.
Subsequent `build_vocabulary_preview.py` runs read those decisions and enforce
`validate_jyutping.py` as a mandatory post-generation gate. See
`docs/design/GL-LANGUAGES-PRONUNCIATION-REVIEW-01.md`.

Content-correction and validation notes:
- `selection.json` `sourceCorrections` applies `…都練。` → `…都練習。` on slide
  39 normal / slide 31 fast, with new audio `fsi25c-s-7eb64cceb6`.
- `selection.json` `lexiconAdditions` adds preview-only `w:練` (`lin6`) and
  entries for `怕`, `讀書`, `畢唔到業` (`bat1 m4 dou2 jip6`), `結咗婚`,
  `好多`, `每晚`, `三年`; `textCorrections`/`lexiconUpdates` fix the `bat6`
  explanation, narration cue and sentence lexicon entry to `bat1`.
- `tools/validate_jyutping.py` is the reusable automated validator (missing
  characters/syllables, character-to-syllable alignment, tone numbers, word
  `characters` readings, English meaning, audio/narration); it supports
  `--lesson` and `--all-lessons`. `tools/audit_vocabulary_lesson.py` wraps it
  for the prototype lesson. The builder now fails fast on unlexiconized Han
  characters or reading/count/tone mismatches.

## Original prototype record

This directory contains the generated prototype for
`fsi-original-25-day-01` (FSI Lesson 25 Session 1, “Although… still…”).
It is a preview-only experiment; the accepted pilot-10 classroom, database,
runtime and shared preview release were not modified.

## Files

```text
fsi-original-25-day-01-selection.json   curated word selection (core/familiar/gloss-only)
fsi-original-25-day-01-extraction.json  deterministic extractor output (31 new candidates)
fsi-original-25-day-01.glon             normal-track lesson bundle (61 cards)
fsi-original-25-day-01-fast.glon        fast-track lesson bundle (53 cards)
narration/*.json                        remapped narration sidecars (hash-matched)
prompt-roles/*.json                     remapped prompt-role sidecars
lexicon-alignment.json                  word-level lesson alignment and audio relink
player-vocab-01.patch                   first-stage (01) player changes
player-vocab-01a.patch                  cumulative (01A) player changes + evaluation page
pronunciation-review/                   teacher pronunciation review + missing-audio recording pages/server
evaluation/                             teacher evaluation landing page + Caddyfile
```

Tools (in `../tools/`):

- `extract_vocabulary.py` — deterministic new-word candidates against prior
  curriculum lessons.
- `build_vocabulary_preview.py` — writes both bundles, sidecars, alignments and
  applies them to a preview copy.
- `test_vocabulary_preview.js` — Playwright acceptance check for the isolated
  preview.
- `test_pronunciation_review.py` / `test_pronunciation_review_ui.js` —
  pronunciation-review API/builder and browser checks.
- `test_teacher_audio.py` / `test_teacher_audio_ui.js` — teacher recording
  API/normalisation/provenance/builder and browser checks (the UI check builds
  its own temporary preview + Caddy fixture).

## Rebuild

From the repository root, with an isolated copy of the preview release:

```sh
BASE=/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02
Pv=/var/tmp/glon-fsi-vocab-01-preview
cp -a "$BASE" "$Pv"

python3 integrations/glon-languages-card-lessons/tools/extract_vocabulary.py \
  --lesson-id fsi-original-25-day-01 \
  --bundles "$Pv/bundles" --lexicon "$Pv/lexicon.json" \
  --curriculum "$Pv/student/curriculum.json" \
  --output integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-extraction.json

python3 integrations/glon-languages-card-lessons/tools/build_vocabulary_preview.py \
  --source integrations/glon-languages-card-lessons/lessons/fsi-original-25/fsi-original-25-day-01.glon \
  --old-sidecar "$BASE/narration/fsi-original-25-day-01.json" \
  --old-roles "$BASE/prompt-roles/fsi-original-25-day-01.json" \
  --selection integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-selection.json \
  --lexicon "$BASE/lexicon.json" \
  --curriculum "$BASE/student/curriculum.json" \
  --preview "$Pv" \
  --vocab-dir integrations/glon-languages-card-lessons/vocabulary
```

For the 01A evaluation copy, apply the cumulative `player-vocab-01a.patch` to
a fresh copy of the base preview release (from the preview release root use
`patch -p2 < .../player-vocab-01a.patch`; from a root containing `web/` use
`-p1`), copy `evaluation/index.html` if needed (also included in the patch) and
use the 01A `Caddyfile`. The first-stage `player-vocab-01.patch` is retained
for history and targets build `20261214-vocab-01`.

The evaluation preview copy is served on HTTPS port 9481 (IP and loopback)
from `/var/tmp/glon-fsi-vocab-01-preview` with `canto:test`:

```sh
/home/graham/.local/bin/caddy run \
  --config /var/tmp/glon-fsi-vocab-01-preview/Caddyfile \
  --adapter caddyfile
```

Run the acceptance check against it:

```sh
GLON_VOCAB_BASE=https://preview.canto.tungjung.nz/experimental/vocabulary-01 \
GLON_VOCAB_EVIDENCE=docs/design/vocabulary-01 \
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
node integrations/glon-languages-card-lessons/tools/test_vocabulary_preview.js
```

See `docs/design/GL-LANGUAGES-VOCABULARY-01.md` for the teaching methodology,
player findings, evidence and teacher review notes.
