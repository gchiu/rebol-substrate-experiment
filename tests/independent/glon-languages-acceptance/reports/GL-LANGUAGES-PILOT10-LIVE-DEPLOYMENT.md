# GL-LANGUAGES-PILOT10 — live deployment and acceptance

**Result: DEPLOYED AND ACCEPTED.** Pilot-10 is live for the five-student
classroom. No rollback was needed.

| | |
|---|---|
| Date | 2026-12-14 (deployment stamp `20261214T080718Z`) |
| Operator | Claude (Opus 5.5) |
| Approval | the GL-LANGUAGES-PILOT-10 live deployment instruction, after DeepSeek's independent acceptance (`acceptance/pilot10-independent` a6fd146) |
| Kept as before | SQLite and the existing runtime. No Firebird, Web Foundation or experimental runtime change. |

## Live URLs
| Page | URL |
|---|---|
| Student | https://learn.tungjung.nz/student/ |
| Teacher dashboard | https://learn.tungjung.nz/classroom/progress.html |
| Tutorial | https://learn.tungjung.nz/student/tutorial.html |

## Provenance
- **Deployment source:** on GitHub before deploying, as
  `design/glon-languages-policy` 8b199a86:
  - 5840a4e8: the exact live pilot-09 files, which are the rollback target;
  - a04831ad: the pilot-10 candidate;
  - 8b199a86: the deployment and rollback scripts.
- **Tutorial:** `tut-20261214a` from `design/gpk-2-acct-r` 01bc59bc, which
  contains 80684df4.
- **Runtime, unchanged:** `/var/tmp/glon-srs9-runtime/glon-o2` sha256
  196288e4be47d37f…; `web.glon` d9437ad362e2f82a…. These are the identities
  DeepSeek accepted.
- **Deployment source on the VPS** (`p10src`): identical to the commits.
  - App and six web files match a04831ad; the scripts match 8b199a86.
  - The tutorial matches 80684df4, except that `TESTED-BUILD.json` was the
    copy from before the check results were added. I replaced it with the
    committed file before deploying.
- **Candidate DeepSeek tested:** `app-pilot-10.glon` a5785314… differs from
  the deployed `app9457.glon` bd91527c… only in its listening port, 9476
  against 9455.

**Deployed files** (sha256 prefix; each equals the committed candidate):

| File | sha256 |
|---|---|
| `app9457.glon` | bd91527c5fc8eef5 |
| `web/student/cloud.js` | 6b33ca56ec4f66fd |
| `web/student/index.html` | 3e7924b6695fa83b |
| `web/student/style.css` | 28f25ace95efb30a |
| `web/classroom/progress.html` | 8311cabaefb89794 |
| `web/sw.js` | a58f849952923dd2 |
| `web/version.js` | 67471dc8afffceb5 |

`student/tutorial.html` differs from the committed copy only by the build
string, which the deploy script replaces, as `TESTED-BUILD.json` records.

## Preflight
- **Trust boundary:**
  - the backend listens on `127.0.0.1:9455` only, and a direct connection
    from outside fails;
  - both classroom Caddy site blocks contain `request_header
    -X-Glon-Teacher`, and the header is added only on the authenticated
    teacher routes;
  - from the internet, `/classroom/progress.html` and `/api/teacher/students`
    return 401 with or without a forged `X-Glon-Teacher`.
- **Genuine accounts, read-only:**
  - 5 active (IDs 247, 248, 249, 250, 254); active-row hash 857de3c55f347d19;
  - 19 sessions (hash 4dc6133194b1634d); 0 lesson rows;
  - database last written 2026-12-12 06:18 UTC.
- **Deploy dry run:** live pilot-09, candidate pilot-10, 2,760 MB free.

## Deployment
`deploy-pilot10.sh p10src --apply`:
1. Built `web.pilot10-20261214T080718Z` as hard links, with the six web files
   replaced and the tutorial installed.
2. Stopped the service and backed up the database with SQLite's backup API to
   `backups/accounts-pre-pilot10-20261214T080718Z.db`. The integrity check was
   ok: active 5, archived 224, quarantined 8.
3. Swapped the app and the web tree, started the service, and the smoke test
   returned build `20261214-srs9-pilot-10`.

The **candidate database was not used.** The service runs as PID 3043207 with
0 restarts.

**Rollback (not needed):** `rollback-pilot10.sh 20261214T080718Z` restores
`app9457.glon.pre-pilot10-…` and `web.pre-pilot10-…`. It does not restore the
database, so student progress saved after deployment would be kept.

## Acceptance on live (disposable accounts only)

| Check | Result |
|---|---|
| Build identity | `/version.js` gives `20261214-srs9-pilot-10`; the tutorial carries the pilot-10 build and `tut-20261214a` (44 asset references) |
| Public HTTPS | `/student/` and `/student/tutorial.html` return 200; certificate verified |
| Teacher boundary | 401 without login and with a forged header |
| P1–P7 privacy (`pilot09/privacy_probe.py` through `pilot10/run_status_all.py`, prefix `p10l`) | **58/58**: P1 4, P2 7, P3 7, P4 14, P5 2, P6 6, P7 11, plus account set-up and quarantine |
| Dashboard API (`teacher-progress-02/tests/apitest.py`) | **12/12** on a clean run; see the notes below |
| Dashboard and student browser test (`browser_test.py`, live copy using p10lc03/p10lc04) | **25/25**, including identity, saved/pending badge, readable error messages, sequential loading and phone layout |
| Tutorial (`pilot10/tutorial_js_port.py`) | **20/20**, desktop and phone; 39 images; video 1280×900, 77.04 s, 23 cues |
| CSRF | stale and missing tokens refused (P4); same-origin teacher POSTs accepted |
| Genuine accounts after testing | unchanged: active-row hash 857de3c55f347d19, sessions 4dc6133194b1634d, 0 lesson rows |
| Disposable accounts | 9 (`p10l*`, IDs 263–271), all quarantined. Their 23 sessions are all revoked (`revoked_at` set) and the session lookup also requires `status='active'`. Their 34 lesson rows stay with the quarantined accounts. |

**Notes:**
- **First API run: 7/12.** It ran while the privacy probe was creating
  accounts, so the counts changed between requests. That's a measurement
  artefact; the clean run passed.
- **"Default list fast":**
  - failed once with one of five requests at 1.03 s against a 1.0 s limit;
  - passed on the next clean run (max 0.42 s);
  - 60 sequential requests afterwards all took ≤ 0.47 s.
- **Intermittent hang:**
  - one API run stopped when its first request hung for 60 s;
  - one teacher POST failed the same way;
  - both succeeded immediately on retry, and the server did not restart.

  This matches the intermittent request hang already recorded in SRS9
  acceptance. It isn't caused by this deployment: same runtime, same
  network path. The `learn.tungjung.nz` site block has no access log
  (`access.log` was last written 12 Dec), so these requests can't be traced
  on the server. Diagnosing it needs an access log on that block, or packet
  capture.

## Not changed
- the runtime, the schema, the existing Caddy configuration and the
  candidate database;
- Firebird, Web Foundation, frozen S1.
