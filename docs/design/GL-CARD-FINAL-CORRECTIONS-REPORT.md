# GL-CARD-FINAL-CORRECTIONS — build, script visibility, SRS audit and publication gate

Date: 2026-12-07
Build: **`20261207-content06`** (superseded by the SRS and integrated staging build `20261208-srs4`; see `GL-SRS-CORRECTION-REPORT.md`) (staging only)
Staging: **https://127.0.0.1:9446/student/** and
**https://160.30.240.168:9446/student/** (basic auth `canto` / `test`)
Production remains **`20261207-content04`** pending review.

---

## 1. Build cards

The shared build activity is implemented in `web/bundles/cards/card-engine.glon`
and `web/host.js`; no lesson file changed.

- The English production prompt is rendered before reveal.
- Authored Chinese words/chunks become large, separated buttons in a
  deterministic shuffled order.
- Tiles are keyed by their authored source index, so repeated surfaces remain
  distinct tiles.
- Learners place tiles in an assembly area, remove individual tiles, Undo the
  last tile, or Clear the assembly.
- Reveal shows the complete sentence, Jyutping and the card's authoritative
  full-sentence audio (explicit `audio` first, otherwise exact target).
- All 13 existing build cards passed prompt, shuffle, assembly, removal, clear,
  answer, Jyutping and complete-audio checks.
- A repeated-word exercise with two 我 tiles retained distinct source indices
  and placed both independently.

Only CSS was added for the tile/assembly presentation. No new activity or
lesson instruction was introduced.

## 2. Simplified script option

- The Simplified option was removed from the lesson settings select.
- Traditional remains the displayed script even if an old profile saved
  `glon-script=simplified`; the host falls back to Traditional when the option
  is absent.
- Conversion code, `script-map.json`, simplified lexicon forms and character
  forms remain intact. Restoring the option re-enables the existing path.
- Verified: only `Traditional` is offered, `#script` value is `traditional`,
  and `script-map.json` still returns 200 with all 30 mappings.

## 3. SRS audit

Report: **`GL-CARD-SRS-AUDIT-2026-12-07.md`**

Reproduced with a fresh profile, all 12 lessons completed, then one normal
student-page load:

```text
42 unique lexical words
26 unique complete expressions
194 lesson-specific SRS identities
136 lexical identities + 58 synthetic expression identities
reading 194 + listening 194 = 388 due
0 recall, 0 character
all due immediately on epoch day 20794 (2026-12-07)
```

Cause: every lesson-specific identity is enrolled in **two modalities**
(reading and listening). `completeLesson()` creates 134 keys ×2 = 268;
`reconcileReviewEnrollment()` adds 60 alignment-only keys ×2 = 120. There are
94 duplicate per-lesson copies of the 42 unique words and 32 repeated
expression copies. The scheduler was not changed. Full duplicate tables and
workload estimates are in the SRS report.

## 4. Publication validation is automatic

- `tools/authoring/publishing.py` now calls `tools/validate-content.py` at the
  end of every `sync_content()` overlay.
- A missing validator is a publication error, not a skip.
- A non-zero validator exit raises and blocks the overlay.
- `tools/sync-content.py` was run for content 06 and visibly invoked the gate
  (`0 errors`, four source-limit infos) before recording the sync.
- A synthetic failing validator was injected through `GLON_CONTENT_VALIDATOR`;
  `sync-content.py` exited 1 with `CalledProcessError`, proving the gate blocks
  publication. The real gate was then rerun successfully.
- Optional env: `GLON_CONTENT_BASE_URL`, `GLON_CONTENT_AUTH`,
  `GLON_CONTENT_INSECURE`, `GLON_CONTENT_SOURCE_GRAPHICS`; local checks always
  run.
- Installation is part of the integration README; authors do not need to repeat
  resource-completeness instructions.

## 5. Verification

Logs:

```text
/var/tmp/content-audit-content06.out
/var/tmp/browser-audit-content06.jsonl
/var/tmp/full-browser-audit-c06.out
/var/tmp/sync-content-content06.out
/var/tmp/srs-reconciled.json
```

| Requirement | Result |
|---|---|
| Validator | **exit 0**, 4 informational source-limit findings, 0 errors |
| Cards traversed | **296/296**, all 12 lessons complete |
| Target-bearing cards with correct Jyutping | **257/257**, 0 browser mismatches |
| Recall cards with complete answer audio | **110/110**, 0 mismatches |
| Build cards | **13/13** full activity/audio checks |
| Repeated build tiles | distinct indices, both placed correctly |
| Simplified option | hidden; Traditional enforced; map preserved |
| Source-backed character drawings | **41/41** match source and render SVG |
| Production URLs | 69 full-target audio + 43 characters + 12 bundles + core all 200 |
| Browser errors | **0** page errors, **0** console errors |

The four informational validator findings are the known source limits:
佢 and 喺 have no Make Me a Hanzi stroke geometry and no source decomposition.
Their metadata fallback remains documented and functional.

## 6. Scope and publication

No compiler, server, account, scheduler or lesson-text change was made.

Production was not published. The corrected build is staged as
`20261207-content06`; production remains `20261207-content04` for independent
review.

Git records the patches and reports. Apply order for a future production
promotion is the content-05 resource patches followed by the content-06
`gl-card-final-*` patches and the publication-gate patch, plus installation of
`tools/validate-content.py` and `tools/makemeahanzi-graphics.txt`.
