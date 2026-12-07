# Glon Languages — production deployment of presentation3

Date: 2026-12-07
Live site: **https://canto.tungjung.nz/**
Live build: **`20261207-presentation3`**
Player baseline commit: **`e708b6a`**
Freeze/handoff commit: **`d0307bd`**
Deployed release tag: **`gl-languages-prod-20261207-presentation3`**

Status: deployed, externally reachable, student cloud flow verified. Two
teacher-account items remain outstanding because production Caddy/systemd are
root-owned and the operator-held teacher basic-auth credential is not available
to the deploying agent.

---

## 1. Frozen player baseline

Claude's independent review accepted build `20261207-presentation3` as the
frozen lesson-player baseline. It is recorded in:

```text
docs/design/GL-LANGUAGES-PLAYER-BASELINE.md
```

The complete ordered-card reference is
`integrations/glon-languages-card-lessons/AUTHORING.md`, including the
data-only installation contract. The clean curriculum
(`curriculum/clean-curriculum.json`) contains only:

```text
unit-greetings -> fsi-01-day-01 "Hello and goodbye"
```

A data-only installation was exercised in a disposable copy: adding a second
`.glon` bundle and a curriculum entry made it open without any application
change. The copy was then reverted.

## 2. Pre-deployment backup

```text
/home/graham/glon-languages/backups/gl-languages-20261207T190716Z
```

Created mode 0700 and verified with `tar -tzf`:

```text
e88ada54...  bin.tar.gz      328K   old bin/glon, glon-lib, server.glon
d3bb19d0...  data.tar.gz      91M   data/ (publishing, authoring, TLS)
2a97bd98...  deploy.tar.gz    3.0K  deploy templates/services
629edddf...  web.tar.gz       82M   pre-deploy web tree
```

Pre-deploy state: 107 active lessons, 133 top-level bundles, 594 WAV files,
302 lexicon words, production build `20261204-54`, backend PID 697760.

A consistent SQLite backup of the post-seed accounts database is also kept at
`private/accounts-after-verification.db` (integrity `ok`), with a separate
`PRIVATE-SHA256SUMS`. No learner database existed before this deployment.

## 3. What was deployed

Static/player:

- `host.js`, `style.css`, `preview.html`, `index.html`, `version.js`, `sw.js`,
  the repaired CantoFont subset, `status`;
- the accounts student app (`student/app.js`, `cloud.js`, `index.html`,
  `learner.js`, `scheduler.js`, `style.css`) plus the fix-2 goal changes;
- the ordered-card interpreter (`bundles/cards/`) and
  `bundles/fsi-01-day-01.glon`;
- the staging lexicon superset (311 words; no production-only word was lost);
- the clean curriculum.

Content publishing:

- `data/publishing/content/student/curriculum.json` = clean curriculum;
- `data/publishing/content/bundles/fsi-01-day-01.glon` added;
- existing audio, bundles, lessons, authoring data and old curriculum retained
  (old curriculum remains in the pre-deploy backup).

Backend:

- server-profile runtime built with
  `MODULES=http,sec,sqlite,loop MEM_PROFILE=server` (SHA-256
  `c94eb7e2…`), installed as `bin/glon.real`;
- `accounts.glon` (accounts app listening on loopback `8446`);
- a supervised `bin/glon` wrapper and a loopback Caddy TLS proxy on `8443`
  that strips client-supplied `X-Glon-Teacher` before forwarding to `8446`.

The production systemd unit and `/etc/caddy/Caddyfile` were **not** modified.
The wrapper preserves the unit's original `ExecStart`; the main Caddy continues
to proxy to `127.0.0.1:8443`. The wrapper and proxy are preserved under
`integrations/glon-languages-production/`.

## 4. Verification

External transport:

```text
https://canto.tungjung.nz/student/  (no auth)   401
https://canto.tungjung.nz/student/  (canto)    200
http://canto.tungjung.nz/                      308 -> https
TLS certificate                                Let's Encrypt, CN=canto.tungjung.nz,
                                               valid 2026-12-03 .. 2027-03-03
```

Build and curriculum:

```text
/version.js            20261207-presentation3
/student/curriculum.json  unit-greetings, 1 lesson
```

Student cloud and progress (headless Chromium, real production URL):

| Check | Result |
|---|---|
| Cloud login `reviewpilot` | 200, panel shows `Cloud: Review Pilot` |
| Local learner profile backup before first merge | present, old `legacy-001` progress retained |
| Lesson `fsi-01-day-01` opened and completed | PASS |
| Audio playback `fsi-01-01-1.wav` | `currentTime 0.677`, `paused false`, `readyState 4`, no error |
| Character exploration | panel opened, attribution and mnemonic disclaimer present |
| Server row after completion | `completed: 1`, `last_slide: 15`, SRS items present |
| Second browser login | completion and SRS item restored |
| Page errors / renderer crashes | none |

Teacher / authoring:

| Check | Result |
|---|---|
| `/author/` with student basic auth | 401 |
| `/classroom/` with student basic auth | 401 |
| `/api/authoring/health` with student basic auth | 401 |
| `/author/` and `/classroom/` direct on loopback app | 200 |
| Authoring worker health (with internal header) | 200 |
| `/api/teacher/progress` with student auth + spoofed header | 403 (header stripped) |

Preserved resources after deployment:

```text
top-level bundles   134  (133 old + fsi-01-day-01)
audio files         594
lexicon words       311
active lessons        1
publishing drafts   7 directories retained
authoring usage     retained
```

## 5. Rollback

The pre-deploy runtime was rehearsed on a high port: the old binary from
`bin.tar.gz` served `/status` and `/student/` with 200.

Rollback path:

1. `tar -xzf $BK/bin.tar.gz -C /home/graham/glon-languages` restores the old
   `bin/glon`, `bin/glon-lib` and `server.glon`.
2. `kill -9 <MainPID>` of `glon-languages.service` makes systemd restart the
   restored old binary; its cgroup stops the wrapper's app and proxy.
3. If static rollback is required, restore `web.tar.gz` and `data.tar.gz` and
   remove the integration-only files
   (`web/student/cloud.js`, `web/classroom/progress.html`,
   `web/bundles/cards`, `web/bundles/fsi-01-day-01.glon`).
4. Keep `private/accounts.db` and its backups.

The supervised wrapper was exercised during the deployment: an accounts
fail-stop caused it to stop both children and systemd restarted the service
automatically.

## 6. Outstanding issues

1. **Production Caddy teacher route is absent.** The production Caddyfile is
   the pre-ACCT-R4 template: it has `/author/`, `/classroom/` and
   `/api/authoring/*`, but no `/api/teacher/*` route and no site-wide
   `request_header -X-Glon-Teacher`. The proxy therefore strips the header and
   the accounts teacher progress/account API returns 403. Enabling it requires
   the privileged Caddy update documented in
   `integrations/glon-languages-production/README.md`.
2. **Teacher basic-auth verification is blocked.** The student account works,
   but the teacher password is root-only
   (`deploy/.caddy-teacher-password`) and the agent cannot read it or sudo.
   `/author/` and `/classroom/` are present and reject student access; a
   successful teacher login was not re-verified.
3. **Accounts teacher-create fail-stop.** `POST /api/teacher/students` can
   halt the accounts machine (the runtime recovers via the wrapper). The
   `reviewpilot` verification account was seeded directly into SQLite instead.
   Student login, lesson writes, SRS and restore are unaffected. This is an
   accounts-app/runtime issue to fix before exposing the teacher API.
4. **Pilot account.** `reviewpilot` exists on the production accounts database
   for verification; its password is held outside the repository. Remove or
   reset it when the teacher account workflow is available.

## 7. Scope

No lesson content, lexicon meaning, teaching instruction, interpreter,
presentation behaviour or production Caddy file was changed. The existing
authoring interface, archived lessons, lexicon, audio and learner progress are
preserved. The clean curriculum is the only active pathway.
