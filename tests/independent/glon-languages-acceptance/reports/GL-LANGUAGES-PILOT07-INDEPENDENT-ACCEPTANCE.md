# GL-LANGUAGES-PILOT07-INDEPENDENT-ACCEPTANCE

Independent acceptance of classroom candidate `20261211-srs9-pilot-07`
(DeepSeek, policy branch `18e8331`), served on the isolated candidate port
9467 from `candidate-pilot-07/web`, backend `glon-pilot-07-backend.service`
on 127.0.0.1:9458. Tested 2026-12-11 from WSL with disposable accounts only.

**Candidate decision: PASS — promote pilot-07.** All three pilot-06 blockers
are corrected, existing browsers migrate, accounts stay isolated and cloud
progress persists and restores. Two checks of the unchanged 38-check suite
fail on assertion details, analysed below; neither is a defect.
**Five-student enrolment: conditional PASS**, final once the post-promotion
live checks (below) pass on the live classroom; G13 stays open until then.

## Identity and provenance

- Bundle `pilot-07-candidate.tar.gz` sha256 `c8f6e066…`, equal to the record
  and to the copy in commit `18e8331`.
- All 9 served candidate files pass `sha256sum -c` against the commit's
  `candidate-SHA256SUMS` (version.js, sw.js, host.js, style.css,
  student/app.js, tutorial.html, classroom/progress.html, both app files).
- The committed `app-pilot-07.patch` applied to the live `app9457.glon`
  (`32b3dff9…`) reproduces `app-pilot-07-live.glon` (`3718679d…`) byte for
  byte; `app-pilot-07.glon` differs from it only in `http/listen`.
- Runtime: `/var/tmp/glon-srs9-runtime/glon-o2` (sha256 `196288e4…`), the
  accepted pilot runtime. Service started 04:17:35 UTC, 0 restarts during
  all testing.
- Player unchanged from pilot-06: `student/app.js`, `student/cloud.js`,
  `student/curriculum.json` and `host.js` are byte-identical to live; root
  `style.css` differs only in the font URL's `?v=` build tag; `version.js`
  carries the new build.
- SQL construction checker on the app: 4 findings, all joins of constant
  literals (`app/save-head`, `app/save-flags`, `app/sync-sql-auto-1`): safe.
- Pre-existing limitation, not introduced by pilot-07: 213 of the 290 served
  executable web files are not in any Git commit (`~/glon-languages` is not
  a repository). The release-source gate of GLON-WEB-FOUNDATION would close
  this; not a pilot prerequisite.

## Results

| Test | Result |
|---|---|
| `pilot06/live_acceptance.py` (unchanged, commit 75a881b4) through `pilot07/run_live_with_origin.py` | **36/38** — two assertion mismatches, below |
| `pilot07/b2b3_probe.py` (B2 SQL, B3 origin) | 29 checks; every hostile request refused, no account changed (two digest flags explained below) |
| `pilot07/sw_probe.py` (B1, upgrades, switching, offline; real Chromium, service workers on) | **23/23** |
| `srs7/isolation.py` (unchanged) through the shim | **38/38** |
| `player-ux/ux02_check.py preview` on the candidate | **32/32** |
| `player-ux/ux_check.py preview` on the candidate | 42/47 (live pilot-06: 46/47) — scripted-click timing, below |
| Tutorial | 39 of 40 files byte-identical to the commit; `tutorial.html` differs only in build label (pilot-07) and asset tag (`tut-20261211c`) |

### Why the suite needs a shim

Since P06-B3 the classroom refuses any teacher POST whose `Origin` is missing,
`null` or foreign. Browsers always send `Origin` on POST, so the dashboard is
unaffected, but the suite's API client is not a browser: unchanged, it stops at
"A disposable account created" (403). `run_live_with_origin.py` makes that
client behave like the dashboard — it adds the site's own origin to
teacher-authenticated POSTs that set none — and leaves explicit `Origin`
headers (check G's cross-site request) untouched. No assertion changed.

### The two live_acceptance failures

1. **D fresh browser restores item states** (local 5, server 5, unequal).
   `pilot07/d_restore_diag.py` compares field by field: every scheduling field
   (interval, ease, reps, due, lapses) of all 15 item-modes is equal; the only
   difference is that the restored browser stores `history: []` on each mode
   where the server stores none (the srs5 restore fix re-creates the empty
   array). No progress is lost. On pilot-06 this check passed only because both
   sides were empty, so pilot-07 is the first build where it compares real
   data. Assertion left unchanged; recorded as a representation difference.
2. **G manage username is not spliced into SQL** (expected 404, got 400). The
   payload `p06-nobody' OR username='<disposable>` is now refused earlier by
   username validation (`app/valid-name`) with 400; the disposable account was
   not touched. Stricter than the assertion expected.

### B2 and B3 (b2b3_probe.py)

- B3: no `Origin`, `null`, foreign origin, own origin with `Sec-Fetch-Site`
  same-site or cross-site, http scheme, other port and suffix host are all 403
  and change nothing; cross-site `/api/teacher/hash` and account creation are
  403 and create nothing; a same-origin edit is applied (control).
- B2: quoting, comment and stacked-statement payloads in the username for
  disable, enable and edit are 400; a 4,000-byte username is 414; quoted,
  non-hex, short, long and empty salt/hash on reset are 400, 8 KB is 413;
  nothing changed in any case; a valid reset is applied (control).
- Two refusals were flagged "digest changed": the account list was identical
  before and after; only the teacher progress digest moved, because it lists
  active accounts and the probe had just enabled the disposable one. The
  display name stayed at the control value throughout.

### Existing browsers (sw_probe.py)

A local proxy serves the candidate at `http://localhost:8491` (a secure
context, so workers run without trusting the self-signed certificate) and can
substitute the real pilot-04 and pilot-06 workers.
- Fresh browser: pilot-07 worker controls the page; sign in then reload shows
  signed in (the P06-B1 failure); no `/api/` entry in Cache Storage.
- Upgrade from pilot-04 and from pilot-06 in an open tab: the old worker first
  caches `/api/session` (negative control, reproduced); the pilot-07 worker
  activates within 1 s, deletes the old caches, and sign-in then reload works.
- Account switching in one browser: B never sees A's session or rows.
- Offline: the student page reloads from cache; `/api/session` fails as a
  network error, never a cached answer.

Finding: if a request through the *old* worker is still waiting on the server
when the update arrives, Chromium holds activation (and the next navigation)
until it completes. Seen only when the candidate stalled a request; with the
page settled, activation took 1 s in every run.

### UX

`ux02_check.py` (realistic pointer) passes 32/32 at 720×450, 1440×900 and
iPhone 13: seven situational cards, no build-card encouragement, word panel
and stroke explorer inside the viewport. `ux_check.py`'s five 720×450
word-panel failures come from its instant scripted click, which on the
candidate had not opened the panel 2.5 s later (it opens at 1440×900); the
player code is byte-identical to live, where the same script passes.

## Observations for operations

- **Intermittent stalls.** About five requests in this session got no reply
  (one `curl` hung over 2 minutes; two dropped connections; one page load
  timed out) while the service stayed up and other requests were served. This
  is the known unexplained-hang limitation; it is frequent enough to retest
  on the live classroom after promotion and to keep for public production.
- **Copied genuine accounts on the candidate.** The candidate database holds
  the 5 genuine students as active accounts, so their passwords work on 9467
  for anyone with the shared site login. Quarantine them in the candidate copy
  or stop the candidate after promotion (as done for pilot-06).
- `p08a` and `p08b` (not created by this test) are active on the candidate.
- The sign-in reproducer `pilot06/sw_session_cache.py` cannot run against the
  candidate (Chromium refuses its certificate); `sw_probe.py` S1 covers the
  scenario. It runs unchanged on the live classroom after promotion.

## Disposable accounts (all quarantined, sessions revoked)

`p06x528c73` (suite; re-enabled by the reproducer and re-quarantined),
`p07swadac0e0`, `p07swb84f4ed`, `p07swab46efb`, `p07swb887234`,
`p07swa610df5`, `p07swbf810e3` (service-worker probe), `p07i2335iso1`,
`p07i2335iso2`, `p07i2335val-ok_85332` (isolation). The five genuine
accounts and their progress were not modified (suite check H: unchanged).

## After promotion (closes G13)

On the live classroom with one disposable account, then quarantined:
`pilot07/run_live_with_origin.py` (expect the same two documented
mismatches only), `pilot07/run_live_with_origin.py --script
sw_session_cache.py`, `ux02_check.py live`, identity and tutorial hashes
against this report, the five genuine accounts unchanged, and a short stall
watch.

## Credentials

The candidate teacher password came from the candidate's private file into a
local mode-0600 file and was not written to Git, OpenViking, logs or this
report. Disposable-account passwords are random and stayed in the work
folder.
