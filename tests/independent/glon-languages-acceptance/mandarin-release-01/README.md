# MANDARIN-RELEASE-01 — independent acceptance tools (Claude)

Report: `../reports/GL-LANGUAGES-MANDARIN-RELEASE-01-INDEPENDENT-ACCEPTANCE.md`. Candidate:
`mandarin-release-01` at `8e8d1666`. Tools reuse `../pilot12/p12stack.sh` (isolated stack: copies of the live
app and web tree, synthetic database) and `../pilot12/p12lib.py`.

| File | Where | Purpose |
|---|---|---|
| `mr_static.py REPO ROOT` | VPS | Candidate contents against a production copy: checksums, scope, beginner identity, curriculum, manifest, audio resolution, metadata |
| `mr_snap.py snap/compare` | VPS | Whole-tree snapshot (sha256, inode, link count); the comparison fails on any change outside `web/courses/mandarin/` |
| `mr_api.py STACK pre/post` | VPS | Synthetic `mrA` (Cantonese class plus Mandarin grant) and `mrB` (no grant); server rows, course separation, access control |
| `mr_browser.py pre/presnap/post/rolledback EDGE PROFILE WORK CREDS` | local | One Chromium with a persistent profile through a fixed `http://localhost:8497` proxy: a real returning browser across the upgrade and the rollback |
| `mr_interrupt.py STACK [CASE…]` | VPS | Ten kill points in the candidate's `apply()`/`rollback()` (`os._exit`), then the candidate's `recover`; classifies the edition as beginner, release, missing or mixed |
| `mr_scriptmap.py EDGE CREDS OUT` | local | One headless Chromium, fresh profile: sign in, open a beginner and two intermediate lessons, record every `script-map.json` response and non-API error |
| `mr_live.py OUT` | local | Live check after deployment: one disposable student (Cantonese class plus Mandarin grant, random in-memory password) opens three lessons in one headless Chromium, then is disabled with the grant revoked |
| `evidence/` | | Logs from every run, including the corrected harness errors; `corrections-bb15edc/` for the second round |

**Order of a full run:**

1. `p12stack.sh setup DIR COMMIT` and `start DIR`.
2. `mr_static.py`, then `mr_api.py pre`.
3. SSH tunnel to the edge port, then `mr_browser.py pre` and `presnap`.
4. `mr_snap.py snap` and the deploy wrapper with `DEPLOY_ROOT=DIR/stage DEPLOY_PORT=<backend> DEPLOY_UNIT=`,
   then `mr_snap.py snap` and `compare`.
5. `mr_browser.py post`, then `mr_api.py post`.
6. The rollback wrapper, then `mr_browser.py rolledback`.
7. `mr_interrupt.py DIR`.

**Re-testing a recovery fix:** put the corrected tool in `DIR/repo` (a `git archive` of the new commit), make
sure `DIR/stage` holds the beginner edition (roll back first if needed), then run `mr_interrupt.py DIR`.

Second round (`bb15edc`): `../reports/GL-LANGUAGES-MANDARIN-RELEASE-01-CORRECTIONS-REACCEPTANCE.md`.
Live deployment (`bb15edc`, 2026-12-18T22:45:51Z): `../reports/GL-LANGUAGES-MANDARIN-RELEASE-01-LIVE-DEPLOYMENT.md`.
