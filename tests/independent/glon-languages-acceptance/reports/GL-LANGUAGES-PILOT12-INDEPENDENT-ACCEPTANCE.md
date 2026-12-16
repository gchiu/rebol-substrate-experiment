# GL-LANGUAGES-PILOT12 — Independent acceptance (Claude)

Date: 2026-12-17. Candidate: `class-enrolment-01` at **25f00fc4** (tree e41f87a4), base 53aa9be3,
build `20261216-srs9-pilot-12`. Not yet published on GitHub.

## Verdict

- **Application: ACCEPT.** Enrolment, supplementary Mandarin access, unified sign-in, per-course
  progress, server-side authorisation, migration and Pilot-11 password/privacy behaviour all passed.
- **Release (G13): NOT READY — two blockers.**
  1. **B1 rollback exposure.** The rollback script, when run with `--allow-supplementary`, lets
     Pilot-11 serve progress for courses whose authorisation was removed (ended enrolment,
     transfer back). Sessions of those students are not revoked, and Pilot-11 does not check
     `/api/sync?course=` on reads. Writes are blocked by the guards; reads are not.
  2. **B2 tutorial relabelled.** Deploy `sed` changes the Pilot-11 tutorial to claim it was
     captured on `20261216-srs9-pilot-12`. Its screenshots, video and `TESTED-BUILD.json`
     (`20261215-srs9-pilot-11`) are Pilot-11, and it does not explain class enrolment or the
     Mandarin edition.

## Environment

Isolated stack on the VPS (`~/.cache/agent-tmp/p12acc.53Za`): live Pilot-11 app and web copied
(not linked), synthetic database built independently with `mksynth_pilot10.py` (no genuine
usernames or hashes), Caddy edge mirroring the live config (strips `X-Glon-Teacher`, basic auth on
teacher routes), random teacher credential in a 0600 file. Pilot-12 deployed with DeepSeek's
`deploy-class-enrolment-01.sh` from the 25f00fc4 tree.

## Results

| Suite | Result |
|---|---|
| `p12_probe.py` (independent API probe) | 85 pass, 0 fail, 1 finding |
| `p12_rollback_probe.py` (rollback, exposure, recovery) | 28 pass, 0 fail, 2 findings (= B1) |
| `p12_browser.py` (Chromium, both editions) | 32 pass, 0 fail |
| `pilot09/privacy_probe.py` P1–P7 (unchanged) | 58/58 |
| `account-management-01/am01_browser.py` (unchanged) | 61 ok, 1 failed, 2 known limitations |
| Isolation: DeepSeek's checker | 454 mutable, 5,104 immutable, 0 problems |
| Isolation: my inode check vs live trees | 0 shared inodes with live web or the pilot-10 rollback tree |
| Mandarin audio manifest | 506 references, 0 missing; 173 narration MP3s |

The one `am01_browser` failure is the old assertion that the forced-change panel says "Sign in to
study". Pilot-12 deliberately replaced that wording (Pilot-11 maintenance item N5); the screenshot
`evidence/shots/a-forced-change.png` shows the corrected, consistent wording. The suite is left
unchanged as a baseline.

### What was verified
- **Enrolment:** teacher creates classes (allowlisted courses; duplicate and SQL-like names
  handled), assigns, transfers, ends; one active enrolment per student under 12 concurrent
  assignments; archived classes refuse new enrolments.
- **Supplementary access:** grant, revoke, regrant; separate English and Mandarin progress;
  16 concurrent two-device saves converge; stale updates rejected.
- **Authorisation:** forged `course` values, unassigned students ("No class assigned"), revoked
  and ended access all refused server-side (403); forged teacher header and student cookies on
  teacher routes refused (401); direct backend 403; foreign Origin 403.
- **Unified sign-in:** one sign-in covers `/student/` and `/courses/mandarin/`; signing out on one
  signs out the other; a Mandarin-primary student on `/student/` gets the edition lock with its
  path and no English lessons.
- **Mandarin edition:** Simplified UI; card 1 plays Mandarin narration; the Cantonese-only replay
  calls `play()` only on `fsi-01-01-1.wav` (no narration); recall answers concealed before reveal
  (no answer text or audio); revealed audio plays offline from the cache; offline progress
  queues and uploads only to the Mandarin course; revoke keeps local progress and locks the
  page; regrant restores it.
- **Migration:** existing tables byte-identical before/after; only the 5 active synthetic students
  enrolled in the default class; restart is idempotent.
- **Pilot-11 behaviour:** teacher reset, forced change, self-service change, P1–P7.

### Rollback (B1 detail)
- No flags: refuses. Both flags: still refuses while revoked-grant progress exists — correct.
- After the operator regrants the revoked student (the only non-overridable condition) and forces
  the rollback, Pilot-11 serves:
  - `synthreal3` (enrolment ended): 3 English rows;
  - `synthreal2` (transferred back to English): 1 Mandarin row via `?course=yue-for-mandarin-01`.
  Their sessions were not revoked, and they can sign in again anyway.
- Re-deploying Pilot-12 drops the guards, restores the 403s and loses no rows.

### Safe forward recovery (tested, D1–D9 pass)
Prefer forward-fixing or restarting Pilot-12. If Pilot-11 must run:
1. Back up the database (SQLite backup API) and check integrity.
2. List affected accounts: active students with progress in a course they have no active
   enrolment or grant for (query in `p12_rollback_probe.py`, phase D).
3. Disable those accounts through the teacher API; this also revokes their sessions.
4. Roll back with the flags.
5. Confirm the disabled accounts cannot sign in; other students study normally.
6. Re-deploy Pilot-12 (or its fix), then re-enable the accounts. Access restrictions are
   enforced again and no progress is lost.

**Recommended fix for B1:** have the rollback script do steps 2–3 itself (or refuse with
`--allow-supplementary` unless those accounts are disabled), and record which accounts it disabled
so the re-deploy re-enables them.

## Other findings (not blocking)
- A supplementary grant is accepted for a quarantined account; harmless while it cannot sign in.
- Known Pilot-11 limitations unchanged: offline unlock with an old password until reconnect;
  serial password hashing.
- `/etc/caddy` on the VPS is root-only, so the live root Caddy file could not be inspected; the
  classroom's own Caddy file was.

## Tutorial (G13)
Do not recapture until B1/B2 are fixed, so the captured build is the one deployed. Required:
- Remove the deploy `sed` relabel of `tutorial.html`; install a regenerated tutorial as Pilot-11 did.
- New sections: "Your class" (primary class, "No class assigned", edition lock) and
  "Supplementary course" (link on the account panel, one sign-in, revoke and regrant behaviour,
  local progress kept).
- Recapture all screenshots and the video on the final Pilot-12 build; new close-ups of the
  account panel with two courses and of the edition lock.
- `TESTED-BUILD.json` with the real build, date and check results; add "Your class" to the
  tutorial test's required sections.
- Decide whether the Mandarin edition gets its own Simplified-Chinese tutorial (it has none).

## Retirement
Completed earlier (commit e85ac66b, OpenViking `glon-languages/vps-retirement-20261216.md`):
dependency removal verified (own TLS certificate, synthetic fixtures, no references, links or
routes); `candidate-pilot-10` and the AM preview stopped by PID and removed after archiving;
`/` free 13,572 → 13,589 MB. Live Pilot-11, its pilot-10 rollback tree and all database backups kept.

## Evidence
`tests/independent/glon-languages-acceptance/pilot12/`: tools (`p12stack.sh`, `p12lib.py`,
`p12_probe.py`, `p12_rollback_probe.py`, `p12_browser.py`, `dbdigest.py`, `inode_isolation.py`)
and `evidence/` (logs, digests, screenshots). No credentials stored. The stack is stopped; its
folder is kept for re-acceptance of the fixes and will be retired afterwards.
