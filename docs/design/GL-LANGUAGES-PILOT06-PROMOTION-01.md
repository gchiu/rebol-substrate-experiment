# GL-LANGUAGES-PILOT06-PROMOTION-01

Date: 2026-12-11
Status: **PASS — pilot-06 player, final tutorial and dashboard filter deployed;
Claude post-deployment UX/persistence check and G13 closure requested**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Live URL: `https://learn.tungjung.nz/student/`
Build: **`20261211-srs9-pilot-06`**
Previous build: `20261210-srs9-pilot-04`

## 1. Preconditions

Confirmed before deployment:

| Check | Result |
|---|---|
| Active students | 5 — `graham`, `pilot01`–`pilot04` |
| `pilot05` | quarantined, ID 251 |
| Archived historical accounts | 224 |
| Active sessions | 0 |
| Genuine progress rows | 0 |
| Clean DB integrity | ok |

The candidate database was **not** used. The live database was preserved.

## 2. Pre-deployment backup

`backups/pilot06-pre-deploy-20261211T012724Z/`

- full pre-deployment `web/` tree (346 MB);
- `app9457.glon`, `Caddyfile`, staging service unit;
- consistent live database backup:
  - SHA-256 `6ade9c4bfc204abb289b1e9233ed046848abc4012b5f3b95e9138b0c9962bd85`;
  - 27,320,320 bytes; integrity ok;
  - 230 students / 1,433 sessions / 17,719 rows;
  - 5 active / 224 archived / 1 quarantined;
- `SHA256SUMS` and `ROLLBACK.txt` (build `20261210-srs9-pilot-04`).

## 3. Deployed changes

Presentation/tutorial/dashboard only:

- `host.js` `7d6333fc…` — player-ux-02;
- `style.css` `f6544007…` — situation/character/dictionary CSS;
- `student/app.js` `95b593a3…` — 15-line prompt-role loader;
- `prompt-roles/` — 70 corrected sidecars;
- `student/tutorial.html` `855fe1cd…` and final `tut-20261211b` assets
  (36 images, 77.04 s video, 23 cues);
- `classroom/progress.html` `5026d3b6…` — active/archived/all filter;
- version stamps and `deploy-meta.json` at pilot-06.

Unchanged:

```text
app9457.glon  32b3dff9…
glon-o2       196288e4…, 350,128 bytes
web.glon      d9437ad3…
cloud.js      1fbb8a91…
learner.js    b768e023…
scheduler.js  c13fb286…
curriculum    cdeb90b1…
```

No authentication, persistence, scheduler or runtime change. The old live
tutorial was moved to `tutorial-pre-pilot06-20261211T012724Z*` as local
evidence; the pre-deployment web copy is the rollback source.

## 4. Deployment

- Static presentation files copied by reviewed diff; prompt-role directory
  added; old tutorial replaced with Claude’s final tutorial.
- Controlled backend restart at 01:28 UTC.
- `glon-accounts-staging.service`: active, `NRestarts=0`.
- `glon-accounts-caddy.service`: active, `NRestarts=0`.
- Served build: `20261211-srs9-pilot-06`.
- `/student/`, `/prompt-roles/...` and `/student/tutorial.html` return 200.

## 5. Verification

### Public HTTPS and authentication

Certificate: `CN=learn.tungjung.nz`, issuer **Let’s Encrypt CN=YE1**, valid to
2027-03-11.

| Check | Result |
|---|---:|
| Student | 200 |
| Teacher page, no auth | 401 |
| Teacher API, no auth | 401 |
| Teacher page, teacher auth | 200 |
| Teacher API, teacher auth | 200 |
| Teacher API with student credential | 401 |

### Student persistence and account state

| Check | Result |
|---|---:|
| `graham` public login / sync / logout | 200 / 200 / 200 |
| `pilot05` with correct password | 401 |
| Archived `editdemo2` | 401 |
| Live DB students / sessions / lesson rows | 230 / 1,434 / 17,719 |
| Statuses | 5 active / 224 archived / 1 quarantined |
| Active sessions | 0 |
| Genuine credentials unchanged vs pre-deploy | yes |
| Candidate DB copied over live | **no** |
| Integrity | ok |

The extra session row is the revoked verification login; no active session remains.

### Teacher dashboard and management

| Check | Result |
|---|---:|
| Progress table | “5 active students” |
| Manage default | 5 rows, “Showing 5 of 230 accounts” |
| Archived/disabled filter | 225 rows |
| All accounts filter | 230 rows |
| Teacher progress API | 200, 5 students |
| Teacher students API | 200, 230 total |
| Enable `pilot05` | 200 |
| Disable `pilot05` | 200; final quarantined |
| Page errors | 0 |

### Tutorial

`tests/tutorial.js` against `https://learn.tungjung.nz`: **20/20 passed**.

The final tutorial hash is identical to Claude’s reviewed candidate asset
(`855fe1cd…`), with “Reading the prompt” replacing “Coming to the classroom”.

### Existing websites

| Host | Result |
|---|---|
| `canto.tungjung.nz` | 301 to `/student/`; public Let’s Encrypt cert; unchanged |
| `preview.canto.tungjung.nz` | 301; public Let’s Encrypt cert; unchanged |
| `tungjung.nz` | 200 on 35.185.44.232 |
| `www.tungjung.nz` | 200 on 35.185.44.232 |

### Logs/resources

Since deployment: 172 requests — 38 × 301, 103 × 401, 31 × 200, **0 × 5xx**.
No halt, OOM, drain or SQLite failure after the last start. No candidate
service remains running.

## 6. Candidate cleanup

After deployment verification:

- `glon-pilot-06-backend.service` stopped;
- `glon-pilot-06-caddy.service` stopped;
- ports 9458/9467 closed;
- candidate tree, final tutorial and bundle retained as build evidence;
- candidate DB was never used by the live service.

## 7. G13 handoff to Claude

Requested independent post-deployment verification:

1. UX check against `https://learn.tungjung.nz/student/` with a disposable
   account: structured prompts, situational card, word panel, character
   explorer, build card, audio.
2. Persistence check: lesson progression, review grading, `Synced.`, fresh
   browser restore.
3. Confirm the final tutorial and dashboard filter on the live build.
4. Report PASS/FAIL and close G13 condition 4.

Use a disposable account created and removed/quarantined through the teacher
API; do not alter the five genuine students’ progress.

## 8. Rollback

```sh
systemctl --user stop glon-accounts-staging.service
cd /var/tmp/glon-card-accounts-stage/private-card-accounts
cp accounts.db accounts.db.pre-pilot06-rollback-$(date -u +%Y%m%dT%H%M%SZ)
cp /var/tmp/glon-card-accounts-stage/backups/pilot06-pre-deploy-20261211T012724Z/accounts.db accounts.db
rm -f accounts.db-wal accounts.db-shm
rm -rf /var/tmp/glon-card-accounts-stage/web
cp -a /var/tmp/glon-card-accounts-stage/backups/pilot06-pre-deploy-20261211T012724Z/web /var/tmp/glon-card-accounts-stage/web
systemctl --user start glon-accounts-staging.service
```

The pre-deployment web copy restores pilot-04 and the old tutorial. The live
database backup restores the cleaned 5-active state.

## 9. Limits

- G13 closure awaits Claude’s independent post-deployment UX/persistence check.
- 17,719 historical test progress rows remain attached to archived accounts;
  they are invisible to the active dashboard and fully archived separately.
- R1/N1, native-review approval and public-production gates remain unchanged.
- Policy commit `42d7b1c` and later release commits remain local-only on
  GitHub until the operator pushes `glon-languages-policy`.

## 10. Records

- Git: this document, `docs/design/pilot06-promotion-01/`, policy/MEMORY.
- OpenViking: `glon-languages/pilot06-promotion-01.md`.
- Pre-deploy backup: `backups/pilot06-pre-deploy-20261211T012724Z/`.
- Tutorial evidence: `docs/design/pilot06-promotion-01/live-tutorial.txt`,
  dashboard screenshot, `postdeploy-verification.json`.
