# GL-SRS6-RUNTIME-DEPLOY-01 — accounts staging runtime correction

Date: 2026-12-09 (UTC)
Status: deployed; staging ready for Claude's independent SRS6 acceptance test.
Scope: accounts staging on port 9455 behind Caddy on 9456 only.
Production and the educational preview were not modified.

## Deployed runtime

| Item | Value |
|---|---|
| Runtime commit | `a4133ff651da5b0587013d08cd91bc138138dff7` |
| Source repository | `/home/graham/repos/glon-worlds-clean` (clean `git archive a4133ff6`) |
| Clean archive | `/home/graham/scratch/glon-runtime-a4133ff6` |
| Build | `make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server` |
| Binary SHA256 | `0f1c42d517e8742d68169566b87e47c022df76b834720fa0f4eb46a093d175d0` |
| `modules/web.glon` SHA256 | `d9437ad362e2f82a6d87d9fa93838bc5ebb23b9e1319dfb566400526e145f54b` |
| Expected prefix | `d9437ad3` — matched |

The clean archive's `modules/web.glon` hash was verified before the build and
again at the deployed path.

## Preserved application

| Item | Value |
|---|---|
| SRS6 application | `a3d44c9` |
| Served build | `20261208-srs6` |
| Staged app | `/var/tmp/glon-card-accounts-stage/app9455.glon` |
| App SHA256 | `e512d4aa39bc75a32b9a1ce0c8a0e084bab9ab1b752cb710484cfea5601eabc2` |
| Web root | `/var/tmp/glon-card-accounts-stage/web` |
| Private/IO root | `/var/tmp/glon-card-accounts-stage/private-card-accounts` |

The application file was not rebuilt or modified. It is the already-deployed
SRS6 application preserved byte-for-byte; the repository label for that SRS6
application is `a3d44c9` and the served build is `20261208-srs6`.

## Running service

Transient user unit: `glon-accounts-staging.service`

```text
WorkingDirectory=/var/tmp/glon-card-accounts-stage
Restart=on-failure
RestartSec=2s
ExecStart=/bin/sh -c "exec /home/graham/scratch/glon-runtime-a4133ff6/glon \
  --http-bridge --host-bridge native \
  --http-cert /home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem \
  --http-bind 127.0.0.1 --http-max-body 65536 \
  --http-root /var/tmp/glon-card-accounts-stage/web \
  --io-root /var/tmp/glon-card-accounts-stage/private-card-accounts \
  --allow-file-read --allow-file-write \
  /home/graham/scratch/glon-runtime-a4133ff6/modules/web.glon \
  /var/tmp/glon-card-accounts-stage/app9455.glon \
  >> /var/tmp/glon-card-accounts-stage/server.log 2>&1"
```

- Listener: `127.0.0.1:9455`
- Caddy: `glon-accounts-caddy.service`, `https://160.30.240.168:9456`
- Caddyfile: `/var/tmp/glon-card-accounts-stage/Caddyfile`
- Caddyfile SHA256: `7e417bc9b5ee1bf63b0b16b89962d1308cde4114e75447ee23edb16a60225b48`
- Authentication unchanged: student Basic Auth `canto`, teacher Basic Auth
  `teacher`; the backend teacher header and app login/session flow are unchanged.
- Server logging is append-redirected to
  `/var/tmp/glon-card-accounts-stage/server.log`.

## Database

| Item | Value |
|---|---|
| Live database | `/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db` |
| Pre-deploy backup | `/var/tmp/glon-card-accounts-stage/backups/accounts-pre-a4133ff6-20261209T213222Z.db` |
| Backup SHA256 | `fe22c17ba32b53b6a92db5c58a2245dc7765972cc3bb9eff30f056561169a5d9` |
| Live counts | 14 students, 23 sessions, 126 lesson rows |
| Backup counts | 14 students, 23 sessions, 126 lesson rows |

The disposable acceptance probe account was removed after verification; the
live and pre-deploy backup counts match.

## Verification (through Caddy and the existing auth)

| Check | Result |
|---|---|
| `GET /student/` with `canto:test` | 200 |
| `GET /version.js` | `20261208-srs6` |
| `GET /api/session` anonymous | 200 `{"student":null}` |
| Teacher account creation | 201 `{"id":39}` |
| Student login | 200, session + CSRF |
| `GET /api/session` authenticated | 200, student + CSRF |
| `GET /api/sync` before save | 200, empty |
| `PUT /api/lesson` with SRS state | 200 `{"ok":1,"version":1}` |
| `GET /api/sync` after save | 200, state returned |
| Service restart | active; sync state persisted after restart |

The SRS state included `items` with reading/listening/recall modalities and a
history entry, and survived a `systemctl --user restart` of the staging unit.

## Rollback

- Old runtime retained: `/home/graham/scratch/glon-runtime-281a3d49`
- Old binary SHA256: `4b6a250eea76126ca0046b94d1e77b5fd612798a5ef3f8d9aeb8826c0341eed3`
- Old `modules/web.glon` SHA256: `9ef3526d4eaabd13d598bb5981619e50a1e5f850d081a5e4628a9ca5bfdd86de`
- Rollback script:
  `/var/tmp/glon-card-accounts-stage/rollback-runtime-281a3d49.sh`
- Pre-deploy unit definition:
  `/var/tmp/glon-card-accounts-stage/backups/glon-accounts-staging-pre-a4133ff6-20261209T213222Z.unit.txt`
- Pre-deploy app:
  `/var/tmp/glon-card-accounts-stage/backups/app9455-pre-a4133ff6-20261209T213222Z.glon`

The rollback script stops the transient unit and starts the same unit with the
281a3d49 runtime, preserving the app, database, web root, Caddy configuration
and logging.

## Not changed

- Production services.
- Educational preview `160.30.240.168:9466` / `preview.canto.tungjung.nz`.
- Caddy configuration or authentication.
- SRS6 application, web content, database schema or learner records.
- Canonical Glon runtime source.

## Ready

Accounts staging on 9456 is running the a4133ff6 runtime and is ready for
Claude's independent SRS6 acceptance test.
