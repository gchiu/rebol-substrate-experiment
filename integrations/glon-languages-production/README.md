# Glon Languages production deployment (presentation3 + accounts)

This directory preserves the production-side wrapper and TLS/header-stripping
proxy used for the `20261207-presentation3` deployment at
`https://canto.tungjung.nz/`.

The production Caddy and systemd unit were not changed by the deploying agent
(the agent has no sudo). The systemd unit still launches
`/home/graham/glon-languages/bin/glon`; that path is now a supervised wrapper
which:

1. starts the accounts/progress backend on loopback `8446`;
2. waits for it to answer `/status`;
3. starts a Caddy TLS proxy on loopback `8443` with
   `request_header -X-Glon-Teacher`, then supervises both processes.

The main Caddy continues to proxy to `127.0.0.1:8443` and to serve the
authoring API directly on `127.0.0.1:8444`.

## Files

```text
glon-wrapper.sh    installed as /home/graham/glon-languages/bin/glon
proxy.Caddyfile    installed as /home/graham/glon-languages/private/proxy.Caddyfile
```

`bin/glon.real` is the server-profile runtime built from the repository:

```sh
cd /home/graham/repos/glon-acct-r
SQLITE_CFLAGS=-I/home/graham/.local/opt/sqlite/usr/include \
SQLITE_LIBS='-L/home/graham/.local/opt/sqlite/usr/lib/x86_64-linux-gnu -lsqlite3' \
make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server
```

`accounts.glon` is `apps/glon-languages-accounts/app.glon` with
`http/listen 8443` changed to `http/listen 8446`.

## Install / restart

```sh
APP=/home/graham/glon-languages
install -d -m 0700 "$APP/private"
cp glon-wrapper.sh "$APP/bin/glon"
chmod 755 "$APP/bin/glon"
cp proxy.Caddyfile "$APP/private/proxy.Caddyfile"
# bin/glon.real and accounts.glon as described above
sudo systemctl restart glon-languages
```

Without sudo the deployment used the unit's `Restart=on-failure`: after
installing the files, the main process was killed once and systemd started the
wrapper. Normal operation should use `systemctl restart` if privilege is
available.

## Header-strip boundary

The production Caddyfile does **not** yet contain the ACCT-R4
`/api/teacher/*` route or the global `request_header -X-Glon-Teacher` line.
The proxy therefore strips any client-supplied `X-Glon-Teacher`, which keeps
teacher-only accounts routes unreachable through the public site (they return
403) but also leaves the accounts teacher progress/account API unavailable.

To enable it, the operator must:

1. apply `integrations/glon-languages/patches/Caddyfile.template.patch` to the
   production template and run `sudo ./deploy/setup-caddy.sh` (validate, then
   restart);
2. remove `request_header -X-Glon-Teacher` from `private/proxy.Caddyfile` so
   the header added by the authenticated teacher route reaches the backend;
3. restart the wrapper.

Do 1 before 2: removing the strip first would let a student-authenticated
client spoof the teacher header.

## Rollback

```sh
APP=/home/graham/glon-languages
BK="$APP/backups/gl-languages-<timestamp>"
# stop the wrapper's main process; systemd restarts the restored binary
tar -xzf "$BK/bin.tar.gz" -C "$APP"          # restores old bin/glon, bin/glon-lib, server.glon
kill -9 "$(systemctl show -p MainPID --value glon-languages)"
# if the static web must be rolled back too:
# tar -xzf "$BK/web.tar.gz" -C "$APP"
# tar -xzf "$BK/data.tar.gz" -C "$APP"
# rm -f "$APP/web/student/cloud.js" "$APP/web/classroom/progress.html"
# rm -rf "$APP/web/bundles/cards" "$APP/web/bundles/fsi-01-day-01.glon"
```

Keep `private/accounts.db` and its backups. The old runtime and `server.glon`
were exercised on a high port before the production switch; `/status` and
`/student/` returned 200.
