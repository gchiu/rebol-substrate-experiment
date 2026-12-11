# GL-LANGUAGES-PILOT07-BLOCKER-REMEDIATION

Date: 2026-12-11
Status: **containment active on live pilot-06; pilot-07 candidate prepared and
regression-tested; Claude independent verification required before promotion**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md`
Live: `https://learn.tungjung.nz/student/` — `20261211-srs9-pilot-06`, contained
Candidate: **`20261211-srs9-pilot-07`** on `9467`, not deployed

## 1. Independent findings

Claude’s report and reproducers are referenced at commit `75a881b4`:

- **P06-B1:** `sw.js` cached every non-HTML same-origin GET, including
  `/api/session` and `/api/sync`; sign-in reloads were served from the cached
  signed-out session, so persistence failed and shared-browser data could leak.
- **P06-B2:** `/api/teacher/manage` concatenated username and salt/hash into
  SQL; a crafted username changed an unintended account.
- **P06-B3:** teacher POSTs accepted foreign/missing origins, so a cross-site
  form with cached Basic auth could mutate accounts.

The literal scripts at `75a881b4` were not present in this checkout and the
commit is not on the remote branch; the findings and reproducer behavior were
reconstructed from the independent report and all three failures were
reproduced on the candidate before fixing them.

## 2. Immediate containment (live pilot-06)

Applied to both site blocks in the staging Caddyfile:

```caddy
@teacher_mutation_containment {
    path /api/teacher/*
    method POST
}
handle @teacher_mutation_containment {
    basic_auth { teacher <private-hash> }
    respond 403
}
```

Result:

| Live public check | Result |
|---|---:|
| Student `/student/` | 200 |
| Teacher GET `progress.html` with teacher auth | 200 |
| Teacher GET `/api/teacher/progress` with teacher auth | 200 |
| Teacher POST `/api/teacher/manage` | **403** |
| Teacher POST `/api/teacher/hash` | **403** |
| Teacher POST `/api/teacher/students` | **403** |

Teacher read access is preserved; mutation is temporarily unavailable publicly.
Caddyfile backup:
`backups/Caddyfile.pre-pilot07-containment-20261211T035227Z` (SHA-256
`5950a417…`, the pre-containment file). Current contained Caddyfile SHA-256
`b8addd79…`. Caddy and backend are active with `NRestarts=0`.

The five genuine accounts and live database were not modified.

## 3. P06-B1 — service worker and API caching

Candidate changes:

- `sw.js` returns immediately for any same-origin `/api/` request;
- cache version is `glon-static-20261211-srs9-pilot-07`;
- activation deletes every older `glon-static-*` cache;
- `app/respond-json` now emits `Cache-Control: no-store` on every JSON API
  response (login/logout already did);
- lesson/static assets keep the existing cache-first/offline behavior.

Evidence:

| Check | Result |
|---|---|
| Fresh install SW active/controller | yes |
| Fresh login, API entries in Cache Storage | none |
| Cache keys after fresh install | pilot-07 only |
| Account switch A → B | Cloud B, no API cache |
| Old pilot-04 cache seeded with `/api/session` + `/api/sync` | purged |
| Old pilot-06 cache seeded likewise | purged |
| `/api/login` `Cache-Control` | `no-store` |
| `/api/session` | `no-store` |
| `/api/sync` | `no-store` |
| Offline static assets cached | 16 paths, no API |
| Offline reload after one online caching load | PASS |
| Lesson completion/review | `Synced.` |
| Fresh-browser restore | completed lesson, 5 items, history 1 |
| Page errors | 0 |

## 4. P06-B2 — parameterised teacher management

Candidate changes:

- status updates, password resets and session revokes use bound parameters;
- reset salt/hash are validated by SQL length and hex checks before update;
- username is validated by `app/valid-name`;
- edit/create were already parameterised and remain so;
- malformed/injected input returns 400/404 and modifies no account.

Evidence:

| Attempt | Result |
|---|---:|
| Same-origin disable / enable | 200 / 200 |
| Username injection `p07a' OR username='p07b2` | 400 |
| After injection | both accounts unchanged |
| Malicious salt/hash reset | 400 |
| After malicious reset | unchanged |
| Valid reset | 200; old password 401, new 200 |
| Edit | 200; new username login 200 |
| Disable / enable | 200 / 200; login 401 / 200 |
| Valid create | 201 |
| Duplicate create | 409 |
| Invalid create | 400 |

No SQL string is built from request data in the teacher management route.

## 5. P06-B3 — same-origin and CSRF protection

Candidate `app/teacher-ok?` now requires, for every teacher POST:

- `Origin` present and not `null`;
- `Origin` equal to `https://` + `X-Forwarded-Host`/`Host`;
- `Sec-Fetch-Site`, when present, equal to `same-origin`.

Missing, null, foreign and cross-site origins return 403. The existing forged
`X-Glon-Teacher` protection remains; the backend stays loopback-only.

| Cross-site attempt | Result |
|---|---:|
| `/api/teacher/manage` | 403 |
| `/api/teacher/students` | 403 |
| `/api/teacher/hash` | 403 |
| `/api/teacher/backup` | 403 |
| Same-origin dashboard manage | 200 |
| Forged header without teacher auth | 401 |

Caddy containment remains in front of the live pilot-06 as defence in depth.
After pilot-07 is promoted, the containment blocks are removed by the prepared
reverse patch once app-level same-origin/parameterisation is verified.

## 6. Candidate identity

| Item | Value |
|---|---|
| Build | `20261211-srs9-pilot-07` |
| Base | `20261211-srs9-pilot-06` |
| Tree | `/var/tmp/glon-card-accounts-stage/candidate-pilot-07/web` |
| URL | `https://160.30.240.168:9467/student/` (outer `canto:test`) |
| Bundle | `https://160.30.240.168:9466/candidate/pilot-07/pilot-07-candidate.tar.gz` |
| Bundle SHA-256 | `c8f6e066fa90e130e275c1b0e5d5fb00b873cabf5fdd9745f3053db1ab6f1395` |
| `sw.js` | `b085d12e…` |
| `version.js` | `47631f4c…` |
| `app-pilot-07-live.glon` | `3718679d…` (port 9455) |
| `student/tutorial.html` | `664a836a…`, `tut-20261211c` |
| Candidate DB | isolated 5 active / 224 archived / 2 quarantined; never deployed |

The candidate includes `app-pilot-07.patch`, `sw.patch`, Caddy containment
patches, the updated tutorial manifest, and all evidence. It contains no
passwords or database.

## 7. Tutorial / G13

The tutorial was captured from the pilot-06 build; pilot-07 has no visual
player change. The guide build reference and asset version were updated to
pilot-07 / `tut-20261211c`; images/video are unchanged. `tests/tutorial.js`
against the candidate: **20/20**.

## 8. Acceptance summary

An equivalent 38-check suite covers B1/B2/B3 and the sign-in reproducer:
`docs/design/pilot07-remediation-01/acceptance-summary.json`.

The literal Claude suite at `75a881b4` is still required for independent
verification. The candidate is provided specifically for that run.

## 9. Deployment decision

**Not promoted.** Live remains pilot-06 with teacher mutations contained.
Pilot-07 becomes deployable only after Claude independently verifies:

1. 38-check acceptance and sign-in reproducer with real browsers/service
   workers;
2. fresh and upgrade paths from pilot-04 and pilot-06 caches;
3. B2/B3 negative tests;
4. live tutorial and dashboard behavior.

After PASS, the deployment applies `app-pilot-07-live.glon`, the changed web
files, final tutorial c, and removes the containment blocks. Runtime and
scheduler stay unchanged.

## 10. Rollback

- Candidate is isolated; live Caddy containment backup is
  `backups/Caddyfile.pre-pilot07-containment-20261211T035227Z`.
- If containment must be rolled back before pilot-07:
  restore that Caddyfile and restart `glon-accounts-caddy.service`.
- If pilot-07 is later deployed, restore the pre-deployment web/app/Caddy/DB
  package recorded at that time.

## 11. Limits

- Exact Claude 38-check scripts unavailable locally; equivalent suite used.
- Candidate services 9458/9467 are temporary and must be stopped after
  acceptance.
- Live pilot-06 still has B1 (student persistence/privacy) until pilot-07 is
  promoted; no real student enrolment should begin.
- G13 remains open until independent verification and deployment.
- Policy branch remains local-only on GitHub.
