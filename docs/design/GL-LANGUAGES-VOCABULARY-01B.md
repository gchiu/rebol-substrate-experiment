# GL-LANGUAGES-VOCABULARY-01B — slide 39 correction and lesson audit

> **Deployment URL update (2026-12-14):** browser-facing development/evaluation URLs follow standing policy §1.1 of `docs/GLON-LANGUAGES-RELEASE-POLICY.md` — only trusted HTTPS on `https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`; raw IPs and non-standard ports are internal loopback backends, not teacher/student URLs. `learn.tungjung.nz` is production-only.

> Continued by `GL-LANGUAGES-VOCABULARY-01C.md` (constructed-answer Jyutping
> alignment, validator and 畢唔到業 `bat1` correction; build
> `20261214-vocab-01c`).

Date: 2026-12-14
Branch: `vocabulary-01`
Build / course release id: `20261214-vocab-01b`
Scope: isolated vocabulary preview only (`/var/tmp/glon-fsi-vocab-01-preview`).
Shared preview (9466), live pilot-10 classroom/SQLite (9470/9476), runtime and
canonical lesson source were not changed. No other lessons converted.

## 1. Reported error

Normal track slide 39 of 61 (fast track slide 31 of 53) showed:

```text
Chinese: 有呀，雖然好忙，但係我每日都練。
Jyutping: … dou1 lin6 zaap6
Audio:    fsi25c-s-e0aab6bcd2
```

The final Chinese character was short-form `練`, while the displayed Jyutping
came from lexicon entry `w:練習` (`lin6 zaap6`).

## 2. Determination: source-content error plus prototype alignment defect

- **Source-content error:** the canonical lesson target used the short form
  `練` in `有呀，雖然好忙，但係我每日都練。`, whereas the teacher-approved
  correction for this card is `有呀，雖然好忙，但係我每日都練習。` (the taught
  lexicon word `練習`, `lin6 zaap6`).
- **Rendering/alignment defect in the prototype:** `build_vocabulary_preview.py`
  special-cased the character `練` and assigned it the lexicon id `w:練習`.
  The host then correctly rendered the reading of `w:練習` (`lin6 zaap6`) for a
  surface that was only `練`. The host renderer itself was doing its job; the
  data pairing was wrong.
- **Audio:** the old recorded clip `fsi25c-s-e0aab6bcd2` was genuinely
  synthesized from the old `練` sentence (its manifest text and resource id
  both correspond to that text), so correcting the Chinese required a new
  recording for consistency.

## 3. Changes in the isolated preview

### 3.1 Source correction and alignment

`integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-selection.json`
now records:

- `sourceCorrections`: replaces slide 39 (normal) / slide 31 (fast) target
  `有呀，雖然好忙，但係我每日都練。` with
  `有呀，雖然好忙，但係我每日都練習。` and replaces old audio id
  `fsi25c-s-e0aab6bcd2` with `fsi25c-s-7eb64cceb6`.
- `lexiconAdditions`: adds preview-only short-form entry
  `w:練` (`traditional: 練`, `jyutping: lin6`, gloss `to practise (short form)`,
  no isolated audio) so remaining short-form `練` sentences align to `lin6`
  rather than `lin6 zaap6`.
- `audioCorrections`: provenance for the new recording.

`build_vocabulary_preview.py` now applies `sourceCorrections` to old cards
when building both tracks, adds `lexiconAdditions` to the preview lexicon
copy, and no longer special-cases `練` to `w:練習`. It was rerun against the
clean base preview inputs to regenerate:

- normal bundle (61 cards, hash `9d54b7f4`) and its narration/prompt-role sidecars;
- fast bundle (53 cards, hash `cfeb23c3`) and its sidecars;
- preview `lexicon.json` (with `w:練`) and word-level alignment for both ids;
- `vocabulary/lexicon-alignment.json`.

Repository prototype bundles/sidecars/alignment were updated to match the
preview copy. The canonical lesson source
`integrations/glon-languages-card-lessons/lessons/fsi-original-25/fsi-original-25-day-01.glon`
is intentionally unchanged (the correction is applied in the isolated
vocabulary prototype layer).

### 3.2 Recorded audio

Generated a new clip for the corrected sentence with the existing Azure
Cantonese voice/rate and preview loudness normalisation:

| Field | Value |
|---|---|
| Resource id | `fsi25c-s-7eb64cceb6` (SHA-256 of corrected text starts `7eb64cceb6`) |
| Text | `有呀，雖然好忙，但係我每日都練習。` |
| File | `audio/fsi25c-s-7eb64cceb6.wav` in the isolated preview copy |
| Duration | 4.528 s |
| Bytes | 217,396 |
| SHA-256 | `ee42b548956f0bac80e7ca34823eb9e745ebd213893b1f60a444f1a5c2e86330` |
| Provider/voice | Azure `zh-HK-WanLungNeural`, rate `-10%`, 24 kHz mono PCM |
| Manifest status | `approved: false` (prototype TTS, like other preview clips) |

The new manifest entry was added only to
`/var/tmp/glon-fsi-vocab-01-preview/audio/manifest.json`; the old clip and entry
remain for history/shared-release integrity. Preview build id and versioned
assets were bumped to `20261214-vocab-01b`. The evaluation page now notes the
01B correction.

## 4. Lesson-wide audit

Tool:
`integrations/glon-languages-card-lessons/tools/audit_vocabulary_lesson.py`.

It audits all 61 normal cards and all 53 fast cards:

- every target-bearing card has a word alignment;
- token surfaces concatenate exactly to the target;
- every token lexId exists in the lexicon and the surface matches the
  lexicon Traditional/Simplified form;
- every target audio resource exists and its manifest text matches the target;
- word-card audio text matches the word;
- every `yue` narration segment has audio and text matching the manifest.

### Issues found and resolution

| Card(s) | Finding | Resolution |
|---|---|---|
| Normal 39 / Fast 31 | Target used 練 but alignment/Jyutping was `w:練習` `lin6 zaap6`; old audio was recorded for 練 | Corrected Chinese to `有呀，雖然好忙，但係我每日都練習。`; alignment token is now `練習` → `w:練習`; new audio `fsi25c-s-7eb64cceb6` |
| Normal 58 / Fast 50 (`你咁忙，仲有冇練廣東話呀？`) | Surface `練` was aligned to `w:練習`, so Jyutping rendered `lin6 zaap6` instead of short-form `lin6`; Chinese and audio used short-form 練 | Added preview entry `w:練` (`lin6`); alignment now renders `lin6 gwong2 dung1 waa2`; Chinese and audio unchanged |
| Normal 59 / Fast 51 (`雖然好忙，但係我每日都練。`) | Same surface/lexicon mismatch (`練` → `w:練習` `lin6 zaap6`) | Added preview entry `w:練`; alignment now renders final `dou1 lin6`; Chinese and audio unchanged |
| Normal 38 / Fast 30 (explanation) | Inline `…每日都練。 (… lin6.)` and narration audio `fsi25c-s-ebe3f2f8ca` all use short form 練 consistently | No change needed |

All other target cards passed alignment/lexicon/Jyutping/audio checks. One
documented variant is reported as a note rather than an error: word card
`瞓唔著` uses existing clip `word-fan3-m4-zoek6` whose manifest source text is
`瞓唔着` (same spoken word `fan3 m4 zoek6`); this is the documented audio
relink from GL-LANGUAGES-VOCABULARY-01, not a new inconsistency.

Final audit output:

```text
fsi-original-25-day-01: 61 cards audited
fsi-original-25-day-01-fast: 53 cards audited
NOTE ... audio text '瞓唔着' is documented variant for '瞓唔著'
AUDIT_OK: source text, alignment, lexicon/Jyutping and audio manifest consistent
```

## 5. Verification

- `tools/test_vocabulary_correction.js` → `SLIDE39_OK`:
  - normal slide 39 displays `有呀，雖然好忙，但係我每日都練習。`, Jyutping
    `… dou1 lin6 zaap6`, audio resource `fsi25c-s-7eb64cceb6`, and clicking
    Listen served `audio/fsi25c-s-7eb64cceb6.wav` (HTTP 206 partial content);
  - normal slide 58 renders `… mou5 lin6 gwong2 dung1 waa2 aa3`;
  - normal slide 59 renders `… dou1 lin6`;
  - fast slide 31 displays the corrected sentence, `lin6 zaap6`, and the new
    audio resource.
- `tools/test_vocabulary_preview.js` → `VOCAB_ACCEPT_OK` (re-run on 01b).
- `tools/test_evaluation_access.js` → `EVAL_UI_OK` (direct links, track switch,
  evaluation landing page, no runtime errors).
- Audit tool → `AUDIT_OK`.

Preview remains at the same authenticated HTTPS URLs:

- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/evaluation/`
- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal`
- `https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=fast`
- Build: `20261214-vocab-01b`.

Player/deployment changes for 01B are recorded cumulatively in
`integrations/glon-languages-card-lessons/vocabulary/player-vocab-01b.patch`.
