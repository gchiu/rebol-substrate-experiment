# Vocabulary pre-teaching prototype — FSI 25 Session 1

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
player-vocab-01.patch                   player changes applied to the preview copy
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

Apply `player-vocab-01.patch` to the copy (from the preview release root use
`patch -p2 < .../player-vocab-01.patch`; from a root containing `web/` use
`-p1`), then bump the preview copy version to `20261214-vocab-01` as recorded
by the patch.

The prototype preview copy is served on loopback port 9481 from
`/var/tmp/glon-fsi-vocab-01-preview` with `canto:test`:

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
