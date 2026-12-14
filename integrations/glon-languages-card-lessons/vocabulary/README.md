# Vocabulary pre-teaching prototype — FSI 25 Session 1

## Teacher evaluation (GL-LANGUAGES-VOCABULARY-01A/01B, 2026-12-14)

Evaluation landing page:
`https://160.30.240.168:9481/evaluation/` (separate authenticated HTTPS preview,
build `20261214-vocab-01b`).

Direct lesson links:
- Normal (61 cards): `https://160.30.240.168:9481/student/?lesson=fsi-original-25-day-01&track=normal`
- Fast (53 cards): `https://160.30.240.168:9481/student/?lesson=fsi-original-25-day-01&track=fast`

The evaluation page lists the eight missing-audio words and provides direct
lesson buttons. The lesson has a persistent in-lesson Track switch
(Normal/Fast). See `docs/design/GL-LANGUAGES-VOCABULARY-01A.md` for the
evaluation package and sectional-loading investigation, and
`docs/design/GL-LANGUAGES-VOCABULARY-01B.md` for the slide 39 correction,
audio update and lesson-wide audit. `player-vocab-01b.patch` is the current
cumulative player patch from the base preview release; `player-vocab-01a.patch`
is the prior 01A version; `evaluation/` contains the landing page source and
Caddyfile.

Content-correction notes:
- `selection.json` `sourceCorrections` applies `…都練。` → `…都練習。` on slide
  39 normal / slide 31 fast, with new audio `fsi25c-s-7eb64cceb6`.
- `selection.json` `lexiconAdditions` adds preview-only `w:練` (`lin6`) so the
  remaining short-form `練` cards render `lin6`, not `lin6 zaap6`.
- `tools/audit_vocabulary_lesson.py` audits source text, alignment, lexicon/
  Jyutping and audio manifest (run it against the preview copy).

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
evaluation/                             teacher evaluation landing page + Caddyfile
```

Tools (in `../tools/`):

- `extract_vocabulary.py` — deterministic new-word candidates against prior
  curriculum lessons.
- `build_vocabulary_preview.py` — writes both bundles, sidecars, alignments and
  applies them to a preview copy.
- `test_vocabulary_preview.js` — Playwright acceptance check for the isolated
  preview.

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
GLON_VOCAB_BASE=https://127.0.0.1:9481 \
GLON_VOCAB_EVIDENCE=docs/design/vocabulary-01 \
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
node integrations/glon-languages-card-lessons/tools/test_vocabulary_preview.js
```

See `docs/design/GL-LANGUAGES-VOCABULARY-01.md` for the teaching methodology,
player findings, evidence and teacher review notes.
