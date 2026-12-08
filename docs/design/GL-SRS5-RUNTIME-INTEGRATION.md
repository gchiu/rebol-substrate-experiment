# GL-SRS5-RUNTIME-INTEGRATION — 2026-12-08

## Runtime

- Verified runtime commit: **`0c7f0efe`**
- CI-verified archive/commit used for the clean export: **`281a3d498679e711f89e7533532ffaf941e29287`**
- Branch: `design/gpk-2-acct-r`
- Application retained: srs5, commit **`b653e75`**
- No runtime source was modified and no branch was merged.

Clean export:

```sh
mkdir -p ~/scratch/glon-runtime-281a3d49
cd ~/repos/glon-acct-r
git archive 281a3d49 | tar -x -C ~/scratch/glon-runtime-281a3d49
cd ~/scratch/glon-runtime-281a3d49
make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server \
  SQLITE_CFLAGS=-I/home/graham/.local/opt/sqlite/usr/include \
  SQLITE_LIBS='-L/home/graham/.local/opt/sqlite/usr/lib/x86_64-linux-gnu -lsqlite3'
```

Binary:

```text
/home/graham/scratch/glon-runtime-281a3d49/glon
SHA256 4b6a250eea76126ca0046b94d1e77b5fd612798a5ef3f8d9aeb8826c0341eed3
```

`modules/web.glon` and `glon-lib/` are the copies from the same clean export.

## Bridge test

Run in an isolated network namespace because the host's production Caddy owns
port 8443; this changes no production or staging service:

```sh
unshare -rn sh -c 'ip link set lo up; make https-bridge-test ...'
```

Result:

```text
45 passed, 0 failed
HTTPS_BRIDGE PASS
```

The target ends by rebuilding the minimal `MODULES=http` test binary; the final
server binary above was rebuilt afterward with
`MODULES=http,sec,sqlite,loop MEM_PROFILE=server`.

## systemd service

`glon-accounts-staging.service` now runs:

```text
/bin/sh -c exec /home/graham/scratch/glon-runtime-281a3d49/glon \
  --http-bridge --host-bridge native \
  --http-cert /home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem \
  --http-bind 127.0.0.1 --http-max-body 65536 \
  --http-root /var/tmp/glon-card-accounts-stage/web \
  --io-root /var/tmp/glon-card-accounts-stage/private-card-accounts \
  --allow-file-read --allow-file-write \
  /home/graham/scratch/glon-runtime-281a3d49/modules/web.glon \
  /var/tmp/glon-card-accounts-stage/app9455.glon \
  >> /var/tmp/glon-card-accounts-stage/server.log 2>&1
```

`Restart=on-failure` and `RestartSec=2` are retained. The user systemd manager
has `Linger=yes`; Caddy remains under `glon-accounts-caddy.service`.

## Verification

```text
external https://160.30.240.168:9456/student/       200
build                                              20261208-srs5
learner login                                      200
teacher dashboard                                  200
teacher students GET                               200
ordinary progress save                             200, version 1
```

Disposable learner:

```text
site basic auth: canto / test
learner:         srs5review / review1234
teacher:         teacher / test
```

The progress save was `runtime-probe` (`started=1`, `last_slide=3`, version 1)
and remained after a controlled `systemctl --user restart` of the backend.

## Preserved

- srs5 application and bounded SRS storage.
- Existing staging accounts/database.
- All twelve lessons.
- Systemd supervision and combined log redirection.
- Staging database backup:
  `/var/tmp/glon-card-accounts-stage/backups/accounts-20261208T075005Z.db`

No application changes, new features or production deployment were made.
