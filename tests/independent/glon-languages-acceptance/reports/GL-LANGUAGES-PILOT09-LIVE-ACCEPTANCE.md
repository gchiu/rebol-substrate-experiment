# GL-LANGUAGES-PILOT09 — final live acceptance (G13)

Date: 2026-12-12 (UTC). Reviewer: Claude (independent of the implementer, DeepSeek).
Live classroom: `https://learn.tungjung.nz/student/`, build `20261211-srs9-pilot-09`,
tutorial `tut-20261212a`. Deployment commits on `integration/glon-languages`:
5466bfa2 (deploy pilot-09 with corrected tutorial), 717a3304 (reload note).
Candidate acceptance: `GL-LANGUAGES-PILOT09-INDEPENDENT-ACCEPTANCE.md` (4fc001a0).

## Decision

**G13 closed. PASS: enrol the five students in the browser classroom.**
Installed-app (PWA) use on physical devices — iOS Safari home screen, an
installed window — has not been observed by me and is not part of this
decision.

## Deployed identity

| Item | Result |
|---|---|
| Player and service files | all 1,197 files of the accepted candidate tree outside the tutorial and the audio folder are byte-identical on the live site (audio clips were not compared); the 21 teacher-only files were compared with the teacher login. Only `deploy-meta.json` differs, as expected: `status synced`, `courseReleaseId 20261211-srs9-pilot-09`, `tutorialCommit f85c557c` |
| Tutorial | all 41 files under `site/` in f85c557c are byte-identical on the live site (page, 37 images, video, poster, captions) |
| Server application | the live backend loads `app9457.glon`, sha256 25327974…, identical to the accepted `app-pilot-09-live.glon` |
| Runtime | `/var/tmp/glon-srs9-runtime/glon-o2` (196288e4…), the runtime the candidate was accepted on |
| Service | 0 restarts during testing; RSS 38 MB |
| HTTPS | publicly trusted certificate (verification result 0) |

## Live checks (throwaway accounts only)

| Check | Result |
|---|---|
| `pilot09/privacy_probe.py` (P1–P7) on live | **58/58** |
| `pilot06/live_acceptance.py` via `pilot09/run_scoped_state.py` | 35/38; see below |
| Five genuine accounts | unchanged: per-account account and progress records identical before all testing and after it |

The privacy probe covered, on the live site: signed-out view on desktop and
phone; one shared browser used by A, then B, then A; unsaved progress at
sign-out staying with its owner and reaching only that owner; an open tab
locking when another student signs in, with its queue kept and stale tokens
refused (403); Back after sign-out; legacy single-array storage migration;
offline unlock through a local secure-context proxy (wrong and other
students' passwords refused, verifier holds no password, sync afterwards
reports "Synced.").

The suite covered sign-in, lesson completion, review grading, fresh-browser
restoration, grading after restore ("Synced."), teacher dashboard and
account management, and injection and cross-site refusals. Its three
failures:

- **D item states** — differ only in `history: []` locally against `null` on
  the server, on all 15 item modalities; every scheduling value matches
  (confirmed field by field with `pilot07/d_restore_diag.py` using the same
  scoped reader). The same harmless representation detail as pilot-07, -08
  and the candidate. D history and D lesson completion pass.
- **G** — a crafted username is refused with 400 instead of the expected 404;
  nothing changes. Unchanged since pilot-07.
- **H** — the suite's single checksum over all active accounts' progress
  differed between its start and end. Cause not identified: the progress rows
  hold only id, username, display name, started, completed and last-updated.
  An independent per-account snapshot taken before any live test and again
  after all of them shows every one of the five genuine accounts' account
  record and progress record identical, and the active set unchanged (5).

## Accounts

Five throwaway accounts were created through the authenticated teacher route
(prefixes `l09p` for the privacy probe and `l09s` for the suite). All are
quarantined; disabling revokes sessions, and the suite's account's login
returns 401 after disabling. The live classroom ends with 5 active accounts
(the genuine students), 224 archived and the throwaway and earlier test
accounts quarantined. No genuine account was read beyond the teacher list
and progress summaries, or changed.

## Remaining limitations (non-blocking for this pilot)

- Physical-device PWA behaviour not observed (iOS Safari, installed window).
- Local progress remains readable through developer tools on a shared device
  (DeepSeek's documented boundary).
- No HSTS header (future hardening, as agreed).
- Public-production items remain as recorded in the SRS8/SRS9 reports
  (60 s network hangs, slow first restore of long histories, shared-address
  login lockout, heap-fragmentation fail-stop).
