# TEACHER-UI-01 independent acceptance (Claude)

This directory holds the acceptance tools and evidence for DeepSeek's `teacher-ui-01` candidate
(`9869d40a`) against Pilot-12 (`b27f422`). The verdict and findings are in
`../reports/GL-LANGUAGES-TEACHER-UI-01-INDEPENDENT-ACCEPTANCE.md`.

Everything runs against an isolated `pilot12/p12stack.sh` stack with synthetic data. Nothing here touches
production, and no credentials are stored. The stack's teacher login is read from the stack's private
file into memory or the environment only.

## Re-running

On the VPS, run these with the tools under `~/.cache/agent-tmp/p12tools/`, from a stack created with
`p12stack.sh setup DIR teacher-ui-01`. The candidate overlay must be at
`DIR/repo/docs/design/teacher-ui-01/candidate/`.

```sh
T=~/.cache/agent-tmp/p12tools; D=<stack dir>
python3 -I $T/teacher-ui-01/tui_accept.py $D $T/pilot12/p12stack.sh COMPAT FUNC SEC   # then SCALE, LAT, WORST
python3 -I $T/teacher-ui-01/tui_sites.py  $D $D/base/app9457.glon baseline
python3 -I $T/teacher-ui-01/tui_sites.py  $D $D/repo/docs/design/teacher-ui-01/candidate/app9457.glon candidate
python3 -I $T/teacher-ui-01/tui_accept.py $D $T/pilot12/p12stack.sh UPBASE   # candidate on the fresh setup DB, left running
python3 -I $T/pilot12/p12_probe.py $D $T/pilot12/p12stack.sh
python3 -I $T/teacher-ui-01/tui_accept.py $D $T/pilot12/p12stack.sh UP       # candidate on n100, left running, for the browser
```

The browser tests run locally, one Chromium at a time, through an SSH tunnel to the stack's edge port
(`$D/edge.port`):

```sh
TUI_TEACHER_USER=... TUI_TEACHER_PASS=... python3 tui_browser.py https://127.0.0.1:PORT evidence/browser
GLA_HOST=127.0.0.1 GLA_PORT=PORT GLA_SITE_USER=x GLA_SITE_PASS=x GLA_PREFIX=tuiprv \
  GLA_TEACHER_USER=... GLA_TEACHER_PASS=... python3 ../pilot09/privacy_probe.py WORKDIR
```

Each `tui_accept.py` mode switch installs the requested app and classroom pages, plus a fresh copy of the
requested seeded database. Replaced files are moved to `$D/runs/`; nothing is deleted. Stop the stack
with `p12stack.sh stop $D`.

## Files

| File | |
|---|---|
| `tui_seed.py` | synthetic population, `BASE_DB OUT_DB N` (100 / 500 / 1000) |
| `tui_accept.py` | API acceptance phases and measurements; results go to `$D/tui-results.json` |
| `tui_sites.py` | function-site headroom: inserts `func` literals inside the app block, before `app/start` |
| `tui_browser.py` | desktop 1366×900 and mobile 390×844 browser acceptance |
| `evidence/vps/` | COMPAT, FUNC, SEC, SCALE, LAT and sites logs, the Pilot-12 probe log and `tui-results.json`; `runs/` keeps the two invalid site-measurement attempts |
| `evidence/browser.log`, `evidence/browser/` | final browser run and screenshots; `browser-run1..3` are the superseded runs that had test faults |
| `evidence/privacy.log`, `evidence/privacy-probe.json` | Pilot-09 shared-device privacy run against the candidate |
| `SHA256SUMS` | checksums of everything above |

## Round 2: corrections `6a46548e` (2026-12-18)

The verdict is in `../reports/GL-LANGUAGES-TEACHER-UI-01-CORRECTIONS-REACCEPTANCE.md`. Set
`TUI_CANDIDATE=<extracted 6a46548e>/docs/design/teacher-ui-01/candidate` to run any `tui_accept.py` phase
against the corrected overlay. The stack used `$D/repo-6a46548e`, from `git archive`.

| File | |
|---|---|
| `tui_corr.py STACK_DIR` | focused probe for the corrections: NUL 400, error texts, literal searches against the database, the 15-digit paging boundary, concurrent list requests |
| `tui_narrow.py BASE_URL OUT` | 320 px phone: four 96-byte names, real taps, drawer, Close and Grant reachability |
| `tui_rehearse.sh STACK_DIR STACK_SCRIPT CAND` | DEPLOYMENT.md rehearsal on a Pilot-12 stand-in (`tui_accept.py UPPILOT12`); substitutions are marked [S1]–[S4] |
| `tui_sites.py … MODE` | `nested` (function sites only) and `cells` (outer-block elements only), as well as `inside` |
| `tui_guide_seed.py`, `tui_guide_shots.py` | fictional class and screenshots for `integrations/glon-languages-tutorial/teacher-guide/` |
| `evidence-r2/` | round-2 logs, 320 px screenshots, rehearsal backup checksums (no database) |

## Live deployment (2026-12-18, `b211937d`)

Report: `../reports/GL-LANGUAGES-TEACHER-UI-01-LIVE-DEPLOYMENT.md`. Every script reads the teacher login from
`~/.config/glon/learn-teacher.env` into memory and never writes it out.

| File | Purpose |
|---|---|
| `tui_deploy_live.sh WORKDIR` | Runs on the VPS. Executes `DEPLOYMENT.md` at `b211937d` (preflight, backup, D3 capture, install, restart, 11 smoke checks). Deviations are marked [L1]–[L3]. |
| `tui_live_records.py snapshot / compare` | Read-only snapshot of the genuine (active) students' rows. The comparison sorts each difference into student activity, a recorded teacher action or unexplained. Snapshots are private and stay on the VPS. |
| `tui_live_verify.py` | Runs on the VPS against public HTTPS: teacher authentication, both editions and tutorials, the new APIs, and one disposable student (Cantonese class plus a Mandarin grant) that is quarantined at the end. |
| `tui_live_browser.py` | Runs locally: one Chromium at 1280 and 320 px, read-only, saving no screenshots. |
| `evidence-live/` | Deployment, verification, records and browser logs, plus the backup `SHA256SUMS` and `STAT` |
