# Testing Glon Worlds

All tests use disposable directories and loopback networking. No production
database, live server or credentials are used.

## Quick acceptance

From a clean checkout:

```sh
./scripts/worlds-build.sh
make w59-pm-test
```

Expected:

```text
W5.9_PRIVATE_MESSAGES PASS
```

The W5.9 suite creates an empty database, registers three accounts, exchanges
public and private messages, checks a non-participant cannot read or post,
checks replies, image attachments, link-preview images, malformed input,
CSRF, restart and logout/login persistence.

## Full local suite

```sh
./scripts/worlds-test.sh
```

This builds the application and runs:

| Target | Expected |
|---|---|
| `check-frozen-s1.sh` | `OK: S1 substrate frozen at f90496c2…` |
| `w59-pm-test` | `W5.9_PRIVATE_MESSAGES PASS` |
| `w57-m11a-test` | `M11A_PAGINATION PASS` |
| `w57-m11b-test` | `M11B_UI_PAGINATION PASS (184 checks, 0 failures)` |
| `w58-ui-test` | same shared UI harness, PASS |
| `w57-compat-test` | W5.7 UI/registration/invitations/cache/phase B/schema/storage/PWA plus W5.9 PASS |

`w57-compat-test` includes the W5.9 suite, so the PM acceptance runs twice in
the full script. That is intentional: the focused acceptance should fail
before the longer compatibility matrix.

## Individual suites

```sh
make w59-pm-test          # W5.9 public/private message acceptance
make w57-m11a-test        # API pagination and list limits
make w57-m11b-test        # shared UI pagination/DOM harness
make w58-ui-test          # W5.8 administration tabs + W5.9 PM UI
make w57-ui-test          # group UI, permissions, PWA shell parity
make w57-registration-test
make w57-invitations-test
make w57-cache-test
make w57-phase-b-test
make w57-schema-test
make w57-storage-test
make w57-pwa-test
make w57-compat-test      # combined W5.7/W5.9 regression set
```

The test targets build the runtime they need. With pinned headers:

```sh
export GLON_DEPS=$HOME/glon-deps/debian13-amd64/curl-8.14.1-2+deb13u7_sqlite-3.46.1-7+deb13u2
./scripts/worlds-test.sh
```

With system `libsqlite3-dev`/`libcurl4-openssl-dev`, no environment variable is
needed.

## Historical test reference

The W5.7 tests used to require an external K3 worktree. The required migration scripts
and PWA/Caddy fixtures are now tracked under:

```text
tests/support/glon-worlds-w5.7.3/
```

Tests default to that directory. `GLON_K3_ROOT` can still point at an external
historical K3 checkout for audit work. A clean clone must not need the
developer's K3 worktree.

## CI

`.github/workflows/glon-worlds.yml` builds and runs the full local suite on a
fresh Ubuntu 24.04 checkout. It installs the system development packages,
builds from source, checks frozen S1, and runs `scripts/worlds-test.sh`. It
does not use a developer worktree or an installed Glon binary.

## Core runtime tests

The broader runtime suite is:

```sh
make test
```

It is substantially longer than the Worlds acceptance set. The required
minimum for a Worlds source release is `check-frozen-s1.sh`,
`make w59-pm-test` and `make w57-compat-test`.

## Notes

- Test account password `password123` is test data, not a credential.
- Tests use self-signed certificates from `tests/https-g1/make-cert.sh`.
- `GLON_BIN` can point tests at a built executable; by default they use
  `./glon` from the checkout.
- Never point a test at live data or a production `--io-root`.
