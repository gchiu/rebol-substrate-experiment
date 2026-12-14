# GL-LANGUAGES-PRONUNCIATION-REVIEW-01 — teacher pronunciation-review facility

> **Deployment URL update (2026-12-14):** browser-facing development/evaluation URLs follow standing policy §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — only trusted HTTPS on `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`; raw IPs and non-standard ports are internal loopback backends, not teacher/student URLs. `learn.tungjung.nz` is production-only.

> Extended by `GL-LANGUAGES-TEACHER-AUDIO-01.md` with the teacher-only browser
> recording facility for missing vocabulary audio
> (`/pronunciation-review/record.html`, build `20261214-preview-path-01`).

Date: 2026-12-14
Branch: `vocabulary-01`
Preview build: `20261214-preview-path-01`
Scope: isolated vocabulary preview only; shared preview (9466), live pilot-10
classroom/SQLite (9470/9476), runtime and canonical lesson source unchanged.
No other lessons were regenerated or converted.

## 1. Teacher review facility

Authenticated HTTPS URL (same preview basic-auth credentials):

```text
https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/
```

It is linked from the vocabulary evaluation landing page under the same `/experimental/vocabulary-01/` preview path.

### Queue shape

Initial isolated-preview lexicon audit:

- **209 flagged sentence lexicon entries**
- **281 differing character occurrences**
- **64 unique discrepancy groups** keyed by `(character, base reading, contextual reading)`

Repeated discrepancies are reviewed once as groups (for example 咁 `gam3 → gam2`:
30 occurrences across 29 entries; 話 `waa2 → waa6`: 30 occurrences; 到
`dou2 → dou3`: 15; 行 `haang4 → hong4`: 15; 哋 `dei6 → dei2`: 12; 嘛
`maa1 → maa3`: 10; 局 `guk6 → guk2`: 10; 所 `so5 → so2`: 10; 聽
`ting1 → teng1`: 10). Greedy grouping is only a workflow aid: no group is
automatically accepted.

### Display and controls

For every group and each affected entry the page displays:

- **Traditional Chinese** sentence with only the differing character(s)
  highlighted;
- **Contextual Jyutping** full sentence with only differing syllable(s)
  highlighted (including their tone digit);
- **Base character readings** from the lexicon `characters` array, with only
  differing characters/readings highlighted;
- **Original audio playback** via the existing manifest recording (HTML audio
  controls);
- current decision/provenance (reviewer, timestamp, accepted/corrected/deferred,
  corrected reading, optional note).

Each group has **Accept contextual**, **Correct all** (corrected Jyutping
syllable input, validated as `^[a-z]+[1-6]$`) and **Defer all**. Each entry
inside a group also has per-entry Accept / Correct / Defer controls so mixed
contexts sharing the same signature can be handled individually. The reviewer
name is recorded from the top field; filters show pending/deferred, all, or
reviewed groups; a decisions log lists all persisted provenance.

Nothing is accepted or overwritten automatically. On first opening all 209
entries / 281 occurrences are pending.

### Persistence and provenance

The isolated preview service (`pronunciation-review/server.py`, bound to
`127.0.0.1:9482`, reverse-proxied by the trusted preview path
`/experimental/vocabulary-01/pronunciation-review/api/*`) writes atomically to:

- `/var/tmp/glon-fsi-vocab-01-preview/lexicon.json`
- `/var/tmp/glon-fsi-vocab-01-preview/pronunciation-decisions.json`
- `/var/tmp/glon-fsi-vocab-01-preview/pronunciation-review/decisions.json`

Each reviewed lexicon word gets a `pronunciationReview` block:

```json
{
  "reviewId": "GL-LANGUAGES-PRONUNCIATION-REVIEW-01",
  "status": "accepted|corrected|deferred|partial|mixed|reviewed",
  "reviewedBy": "Teacher",
  "reviewedAt": "2026-12-14T...Z",
  "originalJyutping": "...",
  "decisions": [
    {
      "charIndex": 4,
      "char": "咁",
      "baseReading": "gam3",
      "contextualReading": "gam2",
      "decision": "accepted",
      "correctedReading": null,
      "resultReading": "gam2",
      "groupKey": "咁|gam3|gam2",
      "reviewer": "Teacher",
      "reviewedAt": "2026-12-14T...Z",
      "note": ""
    }
  ]
}
```

- **Accept** leaves the contextual `jyutping` untouched and records approval.
- **Defer** leaves the reading untouched and records deferred provenance.
- **Correct** replaces only the selected syllable occurrence in the sentence
  `jyutping` (preserving punctuation/spacing), validates the syllable/tone, and
  records `originalJyutping` + corrected provenance. Base `characters` readings
  remain unchanged as the reference.
- Legitimate Cantonese tone changes are never auto-accepted or overwritten;
  they require a teacher decision.

## 2. Subsequent lesson generation and mandatory validation

`build_vocabulary_preview.py` now:

1. loads teacher decisions automatically from
   `<preview>/pronunciation-decisions.json` (or
   `--pronunciation-decisions PATH`);
2. merges teacher `jyutping` and `pronunciationReview` provenance into the
   generated lexicon;
3. when a reviewed sentence is also a prototype lesson target, respects
   accepted/corrected contextual readings by creating a deterministic
   contextual word variant (`w:ctx-…`) when the lesson's word-level token would
   otherwise render a different syllable — so regenerated lesson cards use the
   teacher-approved reading;
4. runs `validate_jyutping.py` as a **mandatory** post-generation gate for every
   generated lesson: missing characters, missing/extra syllables,
   character-to-syllable alignment, tone numbers 1–6, character reading
   consistency, sentence-entry reading agreement, English meaning and
   audio/narration checks cause the build to fail.

`validate_jyutping.py` now honours provenance: accepted/corrected occurrences
are counted as reviewed, deferred occurrences remain flagged, and provenance
integrity (valid char index, matching result reading, valid decision) is
validated. It reports reviewed/deferred/unresolved counts instead of
re-flagging teacher-approved contexts.

The integration test (`test_pronunciation_review.py`) proves on an isolated
temp preview root: group accept, group defer, per-entry correction, invalid
syllable rejection, persistence in lexicon + decisions file, and a subsequent
builder run that applies a teacher correction to `聽` (`teng1 → ting1`), creates
the contextual variant and passes the mandatory validator.

## 3. Investigation: pre-existing audio-manifest and alignment findings

### 3.1 FSI 04 sequence-number word audio IDs

- Lexicon entries `w:零二一`, `w:三五八`, `w:六七九四` set `audio` to
  `fsi-04-seq-021`, `fsi-04-seq-358`, `fsi-04-seq-6794`.
- The audio manifest has the corresponding recordings with **resourceId equal to
  the Chinese text** (`零二一`, `三五八`, `六七九四`), each pointing at the
  existing files `audio/fsi-04-seq-021.wav`, `audio/fsi-04-seq-358.wav`,
  `audio/fsi-04-seq-6794.wav` (files exist and are readable).
- Card playback for these lessons uses the target text fallback, which resolves
  the manifest text key; however word-popover audio and SRS listening that use
  `word.audio` (`fsi-04-seq-*`) fail to resolve a manifest entry. The audit
  counted 12 card/word occurrences across foundational `fsi-04-day-05` and
  `fsi-04-day-06`.
- Recommended repair (not applied outside the prototype): add explicit manifest
  aliases for the three `fsi-04-seq-*` resource ids (or normalise the lexicon
  audio id to the manifest resource id). No audio files are missing.

### 3.2 Documented word-audio spelling variant

- `w:瞓唔著` uses existing clip `word-fan3-m4-zoek6`; its manifest source text
  is `瞓唔着` (same spoken word `fan3 m4 zoek6`). This is the documented
  `audioRelink` from GL-LANGUAGES-VOCABULARY-01, not a new or audible defect.
- All 629 sentence lexicon entries resolve an audio resource and all referenced
  files exist. Across all 1,583 lexicon words, the only three unresolved
  manifest resource ids are the FSI 04 sequence ids above.

### 3.3 FSI 16 Session 1 slide 21 alignment gap

- `fsi-original-16-day-01` slide 21 is a `build` card with tokens
  `我 / 琴日 / 喺屋企 / 打麻雀` and target `我琴日喺屋企打麻雀。`.
- The identical target and token alignment already exist on slides 19 and 20
  (`introduce`/`listen`) in the same lesson's lexicon alignment.
- The base alignment builder omitted this build-card entry (build cards
  normally use chip tokens; this is the only multi-word build target missing
  alignment, while the other build target `三個人` resolves through a direct
  word entry). The host can still render the card via component word lookup,
  but the build answer has no explicit word-level alignment entry.
- Recommended repair (not applied to wider lessons): copy the slide 19/20
  alignment to key 21 (or add the exact sentence word entry). One card affected,
  isolated preview only.

## 4. Verification

- `test_pronunciation_review.py` → `PRONUNCIATION_REVIEW_API_OK`
- `test_pronunciation_review_ui.js` → `PRONUNCIATION_REVIEW_UI_OK` (64 groups,
  209/281 stats, highlighted 咁 `gam3→gam2` vs 聽 `ting1→teng1`, audio URL,
  evaluation link, no console errors)
- Existing vocabulary tests were run after integration; live classroom/shared
  preview ports remain untouched:
  - shared preview 9466 pid 1214254
  - pilot-10 Caddy 9470 pid 2960927, backend 9476 pid 2960926
  - isolated vocabulary review Caddy 9481 + API 127.0.0.1:9482.
