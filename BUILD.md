# Building Glon Worlds

This document builds the complete Glon runtime and the Glon Worlds server from
tracked source. It does not use a prebuilt binary, a developer worktree, a
production database or production credentials.

## Tested environment

The W5.10 clean build was verified on:

| Tool | Version |
|---|---|
| OS | Debian GNU/Linux 13 (trixie), amd64 |
| compiler | gcc 14.2.0 |
| make | GNU Make 4.4.1 |
| Python | 3.13.5 |
| OpenSSL | 3.5.9 |
| SQLite runtime | 3.46.1-7+deb13u2 |
| libcurl runtime | 8.14.1-2+deb13u7 |

Linux x86_64 is the supported build target for this milestone. macOS and
native Windows are not verified.

## Prerequisites

On Debian/Ubuntu:

```sh
sudo apt-get update
sudo apt-get install -y build-essential libssl-dev libsqlite3-dev \
    libcurl4-openssl-dev openssl python3
```

The complete application needs the file, HTTP, SQLite, security, task and
preview host modules. `make worlds-build` selects:

```text
MODULES=file,http,sqlite,sec,task,preview
MEM_PROFILE=server-https
```

`sqlite` selects `loop` as a dependency. The server-https profile is required
for the task slots and loader capacity used by Glon Worlds.

### Pinned dependency headers (optional)

If the development headers are not installed system-wide, use the pinned
Debian 13 header tree recorded in `MANIFEST`:

```sh
export GLON_DEPS=$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2
```

`scripts/worlds-build.sh` detects `GLON_DEPS` automatically. Its `MANIFEST`
records the exact package versions and SHA-256 values. Runtime libraries
(`libsqlite3-0`, `libcurl4t64`, `libssl3t64`) are installed by the operating
system; only the headers and link flags come from `GLON_DEPS`.

## Clean build

From a fresh clone:

```sh
git clone --branch development/glon-worlds-k2-integration \
    https://github.com/gchiu/rebol-substrate-experiment.git glon-worlds
cd glon-worlds
./scripts/worlds-build.sh
```

Outputs:

- `./glon` — the native Glon CLI/runtime;
- `./glon-lib/` — the core Glon libraries copied beside the executable;
- `.glon-config` — the exact modules/profile/compiler configuration;
- `build/profile/server-https/` — the generated memory profile;
- `third_party/civetweb/civetweb.o` — built from the tracked CivetWeb source.

Verify frozen S1:

```sh
./check-frozen-s1.sh
# OK: S1 substrate frozen at f90496c2...
```

The build must not use a pre-existing `glon`, `glon-lib/`, `build/`, WASM file
or `civetweb.o` from another checkout.

## First run with an empty database

The server intentionally uses additive migration scripts for the group and
message schema. A new empty database needs a short bootstrap:

```sh
rm -rf var/worlds
mkdir -p var/worlds/web
cp examples/glon-worlds-g3b/web/* var/worlds/web/
tests/https-g1/make-cert.sh
```

Start the server once to create the base users/auth tables:

```sh
./glon --host-bridge native --http-tasks --http-threads 6 \
  --http-bind 127.0.0.1 --http-cert tests/https-g1/.cert/server.pem \
  --io-root var/worlds --allow-file-read --allow-file-write \
  --http-timeout-ms 30000 --http-max-body 4096 \
  modules/web.glon modules/json.glon \
  examples/glon-worlds-g3b/server.glon
```

In another terminal, create the first pilot accounts:

```sh
curl -k -X POST https://127.0.0.1:8443/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","display_name":"Alice","password":"password123"}'
curl -k -X POST https://127.0.0.1:8443/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"bob","display_name":"Bob","password":"password123"}'
```

Stop the server, then apply the tracked schema/message migrations:

```sh
python3 tests/support/glon-worlds-w5.7.3/scripts/w5.7-migrate.py --io-root var/worlds
python3 tests/support/glon-worlds-w5.7.3/scripts/w5.7e-messages.py --io-root var/worlds
```

Restart the same server command. Sign in at `https://127.0.0.1:8443/` as
`alice/password123`. Test accounts are disposable; use different passwords for
anything beyond local testing.

The W5.9 acceptance suite automates this bootstrap and is the recommended
functional check:

```sh
make w59-pm-test
```

## Rebuilding

- `make clean` removes generated binaries and `glon-lib`.
- Changing `MODULES`, `MEM_PROFILE` or `CFLAGS` rebuilds the binary through the
  build-configuration stamp.
- Changing a profile regenerates `build/profile/<name>/` and relinks.
- Do not commit `glon`, `glon-lib/`, `build/`, `.glon-config`, certificates,
  databases, media or test temporary data.

## Production

Production deployment (systemd, Caddy, TLS, backups, live database) is outside
this source-build document. See `RELEASE.md` for a source release; deployment
must be explicitly approved and is never part of a clean build.
