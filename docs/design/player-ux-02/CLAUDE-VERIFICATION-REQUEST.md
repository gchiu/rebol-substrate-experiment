# Claude independent verification request — player-ux-02

Date: 2026-12-10
Target: **`20261210-player-ux-02`**
URL: `https://160.30.240.168:9466/student/` (`canto`/`test`)
Classroom: still `20261210-srs9-pilot-04`; do not promote until this check passes.

## Scope

Verify the corrections to the player UX before classroom promotion. The
classroom was rolled back from pilot-05 for this check.

## Checklist

1. **Situational roles (7 cards):** `fsi-01-day-01` s10/s19/s20,
   `fsi-01-day-02` s24, `fsi-01-day-05` s10, `fsi-03-day-05` s19/s20.
   Each shows `Respond in Cantonese` plus a soft situation panel; no
   `.prompt-sentence`, no encouragement.
2. **Encouragement:** build cards show no encouragement. The genuine
   `fsi-original-25-day-01` s5 shows `Take your time.`.
3. **Encouragement reconciliation:** the actual `player-ux-01` sidecars had 36
   automatically inserted build-card lines, not 60. The remaining 118 are
   verbatim in the source prompts. Review `roles-audit.json` and state whether
   any of the 118 should be treated as unsolicited.
4. **720×450 word panel:** measure from the in-page popup insertion
   (`MutationObserver`) or a visible-coordinate click, not Playwright locator
   action time. Expected ~5–16 ms, sheet inside the viewport, no nav overlap.
5. **720×450 character panel:** open a word, tap a character, confirm the
   stroke stage and Replay/Pause/Next stroke are visible; Next stroke advances
   the counter (observed 4/11 → 5/11).
6. **Tutorial:** run the updated tutorial checks against
   `https://160.30.240.168:9466/student/tutorial.html` and confirm the
   “Coming to the classroom” section is still appropriate while the classroom
   remains pilot-04.
7. **Regression:** no page errors; dictionaries/audio/review/cloud behavior
   unchanged from the prior classroom check.

## Evidence

- `docs/design/GL-LANGUAGES-PLAYER-UX-CORRECTIONS-02.md`
- `corrections-results.json`
- `roles-audit.json`
- `tutorial-check-results.json`
- `situational-1440.png`, `build-no-encouragement-1440.png`,
  `character-720x450.png`
- `player-ux-02.patch`

## Decision requested

Return PASS / FAIL / conditional PASS. If PASS, the next step is the
diff-only classroom promotion and tutorial recapture against the new classroom
build. If FAIL, list the card/viewport and expected behavior.
